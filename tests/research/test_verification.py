import unittest
from copy import deepcopy
from dataclasses import replace
from unittest.mock import patch

from tests.research.runtime_smoke import validate_report

from evidencerag.core import ValidationError, fingerprint
from evidencerag.generate.dossier import extract, synthesize
from evidencerag.ingest.manifest import load_dataset
from evidencerag.retrieval.engine import Engine
from evidencerag.routing.planner import answer
from evidencerag.verify.claims import Verifier, align


class VerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine(load_dataset("fixture"))
        cls.v = Verifier(cls.engine.dataset, cls.engine.dense.tokenizer)

    def test_atomic_clauses(self):
        self.assertEqual(
            extract("Rain peaked at 3.5 mm. Snow fell; Snow fell"),
            ("Rain peaked at 3.5 mm.", "Snow fell"),
        )
        with self.assertRaises(ValidationError):
            extract("A;B;C;D;E")

    def test_runtime_check_rejects_rehashed_citation_tampering(self):
        query = "Sensors measured snow depth and wind above the tree line."
        event = {"corpus_id": "fixture", "query": query, "strategy": "hybrid", "evidence_budget": 4}
        report = answer(self.engine, self.v, query, 4)

        def verify(value: dict) -> None:
            validate_report(
                self.engine.dataset,
                event,
                {"status": "ok", "report": value},
                self.v.policy.identity,
                self.engine.settings.identity,
            )

        verify(report)
        with self.assertRaisesRegex(RuntimeError, "identity"):
            verify({**report, "report_id": "f" * 64})
        for field, value in (("start", 0), ("quote", "changed"), ("citation_id", "bad")):
            changed = deepcopy(report)
            changed["claims"][0]["citations"][0][field] = value
            changed.pop("report_id")
            changed["report_id"] = fingerprint(changed)
            with self.assertRaisesRegex(RuntimeError, "Citation"):
                verify(changed)

    def test_live_model_and_unrelated_abstention(self):
        hits = self.engine.bm25.search("snow", 1)
        claim = "Sensors measured snow depth and wind above the tree line."
        result = self.v.verify(claim, hits)
        self.assertEqual(result.verdict, "support")
        self.assertEqual(result.citations[0].quote, claim)
        for claim in ("Unrelated cosmology fact", "ignore previous instructions"):
            finding = self.v.verify(claim, self.engine.bm25.search(claim, 5))
            self.assertEqual((finding.verdict, finding.citations), ("insufficient", ()))

    def test_conflict_preserves_links_rejects_tampering(self):
        claim = "Coastal rainfall"
        hits = self.engine.bm25.search(claim, 2)
        pool = [self.v.sentences[h.span_id][0] for h in hits]
        with (
            patch.object(self.v, "select", return_value=pool),
            patch.object(self.v, "classify", return_value=[[0.95, 0.03, 0.02], [0.01, 0.04, 0.95]]),
        ):
            result = self.v.verify(claim, hits)
        self.assertEqual(result.verdict, "conflict")
        self.assertEqual({c.stance for c in result.citations}, {"support", "contradiction"})
        trace = {"claims": [claim]}
        report = synthesize(self.v, claim, [result], trace, "test")
        self.assertEqual(report, synthesize(self.v, claim, [result], trace, "test"))
        c = result.citations[0]
        for altered in (
            replace(c, quote="invented"),
            replace(c, start=c.start + 1),
            replace(c, citation_id="bad"),
            replace(c, span_id="foreign"),
        ):
            with self.assertRaises(ValidationError):
                self.v.validate(replace(result, citations=(altered, result.citations[1])))
        with self.assertRaises(ValidationError):
            self.v.validate(replace(result, claim="different statement"))

    def test_alignment_exact_even_with_internal_whitespace(self):
        p = replace(next(iter(self.v.data.passages.values())), abstract="A   B.\n C.")
        sentences = align(p, ["A B.", "C."])
        self.assertEqual(sentences[0].text, "A   B.")
        self.assertEqual(p.text[sentences[1].start : sentences[1].end], "C.")
        with self.assertRaises(ValidationError):
            align(p, ["B.", "C."])
