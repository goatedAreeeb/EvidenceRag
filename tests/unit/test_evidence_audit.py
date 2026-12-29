"""Small synthetic checks, plus public accounting checks with no stored predictions."""

import json
import unittest
from pathlib import Path
from typing import ClassVar

from eval.assessment import annotation, assess
from eval.evidence_audit import classify, compare

from evidencerag.api.benchmarks import benchmarks
from evidencerag.core import ValidationError, fingerprint


class OutcomeTests(unittest.TestCase):
    sizes: ClassVar = {"paper": 4}
    gold = annotation(
        {"paper": [{"label": "SUPPORT", "sentences": group} for group in ([0, 1], [2])]},
        sizes,
    )
    a = ("paper", 0, "support")
    b = ("paper", 1, "support")
    c = ("paper", 2, "support")
    d = ("paper", 3, "contradiction")

    def test_joint_requires_a_complete_alternative_and_a_correct_direction(self):
        for label, links, outcome in [
            ("support", {self.a}, "label_only"),
            ("support", {self.a, self.b}, "joint"),
            ("support", {self.c}, "joint"),
            ("contradiction", {self.d}, "wrong"),
            ("conflict", {self.c, self.d}, "conflict_complete"),
            ("conflict", {self.a, self.d}, "conflict_incomplete"),
            ("insufficient", set(), "abstained"),
        ]:
            with self.subTest(outcome=outcome):
                row = assess("1", self.gold, label, links)
                self.assertEqual(classify(row, self.gold, self.sizes), outcome)

    def test_reject_forged_credit_invalid_positions_and_duplicate_links(self):
        row = assess("1", self.gold, "support", {self.a})
        for change in [
            {"complete": 1},
            {"prediction": "insufficient"},
            {"links": [self.a, self.a]},
            {"links": [("paper", 4, "support")]},
            {"links": [("missing", 0, "support")]},
        ]:
            with self.assertRaises(ValidationError):
                classify(row | change, self.gold, self.sizes)

    def test_duplicate_or_foreign_ids_cannot_enter_paired_comparison(self):
        audit = {"partitions": {"audit": {"ids_sha256": fingerprint(["1"])}}}
        for keys in [[], ["2"], ["1", "1"]]:
            with self.assertRaises(ValidationError):
                compare(
                    {"v1": [{"id": key} for key in keys], "v2": []},
                    audit,
                    {"1": self.gold},
                    self.sizes,
                    [["1"]],
                )

    def test_public_counts_reconcile_with_both_original_confusion_matrices(self):
        data = benchmarks()
        record = json.loads(Path("experiments/v2-audit.json").read_bytes())
        decisions = json.loads(Path("experiments/decision-audit.json").read_bytes())
        self.assertEqual(fingerprint(record), decisions["audit_sha256"])
        self.assertEqual(sum(t["count"] for t in decisions["transitions"]), 150)
        for key, score in record["scores"].items():
            row = data["audit"][key]
            matrix = score["confusion"]
            self.assertEqual(row["abstained"], sum(r["insufficient"] for r in matrix.values()))
            self.assertEqual(row["conflicts"], sum(r["conflict"] for r in matrix.values()))
            self.assertEqual(row["answered"] + row["abstained"] + row["conflicts"], row["n"])
            correct = matrix["support"]["support"] + matrix["contradiction"]["contradiction"]
            self.assertEqual(row["joint"] + row["label_only"], correct)
            self.assertEqual(row["wrong"], row["answered"] - correct)
            self.assertEqual(
                row["joint"] + row["complete_in_conflicts"], score["totals"]["complete"]
            )
        delta = (data["audit"]["v2"]["joint"] - data["audit"]["v1"]["joint"]) / 150
        self.assertEqual(delta, decisions["paired_joint_per_claim"]["delta"])
