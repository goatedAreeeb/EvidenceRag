"""Check the live and offline dashboard contracts without downloading models."""

import json
import shutil
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eval.preview import render

from evidencerag.api.benchmarks import SNAPSHOTS, Identity, benchmarks
from evidencerag.core import ValidationError

ROOT = Path("experiments")


class DashboardStudy(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "verification-held-out.json").read_bytes())
        audit = json.loads((ROOT / "v2-audit.json").read_bytes())
        self.live = Identity(
            audit["dataset"], self.record["config_id"], audit["index"], **audit["policies"]
        )

    def test_matching_measurements(self):
        result = benchmarks(self.live)
        self.assertEqual(result, benchmarks())
        self.assertEqual(result["held_out"], self.record["variants"]["hybrid"]["confusion"])
        self.assertEqual([run["sample_count"] for run in result["runs"]], [743, 300])
        self.assertEqual(result["always_abstain_correct"], 64)
        self.assertLess(result["accuracy_interval"]["p025"], 0)
        self.assertGreater(result["accuracy_interval"]["p975"], 0)
        self.assertNotIn("failures", result["audit"]["v1"])

    def test_corpus_policy_index_and_retrieval_drift(self):
        self.assertEqual(benchmarks(replace(self.live, dataset="fixture")), {"runs": []})
        for field in ("v1", "v2", "index"):
            changed = benchmarks(replace(self.live, **{field: "different"}))
            self.assertNotIn("audit", changed)
            self.assertEqual("held_out" in changed, field != "v1")
        self.assertEqual(benchmarks(replace(self.live, retrieval="other")), {"runs": []})

    def test_missing_corrupt_duplicate_and_plausibly_altered_measurements(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in SNAPSHOTS:
                shutil.copy(ROOT / f"{name}.json", folder)
            (folder / "verification-held-out.json").unlink()
            self.assertNotIn("held_out", benchmarks(self.live, folder))
            self.assertIn("audit", benchmarks(self.live, folder))
            path = folder / "decision-audit.json"
            changed = json.loads(path.read_bytes())
            changed["transitions"][0]["count"] += 1
            for raw in (b"{", b'{"x":0,"x":1}', b"x" * 65537, json.dumps(changed).encode()):
                path.write_bytes(raw)
                result = benchmarks(self.live, folder)
                self.assertNotIn("audit", result)
                self.assertEqual(len(result["runs"]), 2)
            (folder / "retrieval-held-out.json").write_bytes(b"null")
            self.assertEqual(len(benchmarks(self.live, folder)["runs"]), 1)

    def test_preview_requires_complete_data_and_embeds_only_aggregate_results(self):
        page = render()
        payload = page.split('<script id="snapshot" type="application/json">')[1].split(
            "</script>"
        )[0]
        self.assertEqual(json.loads(payload)["audit"], benchmarks()["audit"])
        self.assertNotIn("failure_examples", payload)
        self.assertNotIn("saved_rows", payload)
        self.assertNotIn("<script defer src=", page)
        self.assertIn("default-src 'none'", page)
        with (
            patch("eval.preview.benchmarks", return_value={"runs": []}),
            self.assertRaises(ValidationError),
        ):
            render()
