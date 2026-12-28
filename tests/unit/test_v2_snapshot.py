import json
import unittest
from pathlib import Path

from evidencerag.core import sha256


class V2Snapshot(unittest.TestCase):
    def test_recorded_split_model_and_totals(self):
        model = Path("configs/sentence-v2.json").read_text("utf8").encode()
        audit = json.loads(Path("experiments/v2-audit.json").read_bytes())
        self.assertEqual(audit["model_sha256"], sha256(model))
        parts = json.loads(model)["partitions"]
        self.assertEqual(audit["partitions"], parts)
        self.assertEqual(sum(x["n"] for x in parts.values()), 743)
        for scores in audit["scores"].values():
            confusion = scores["confusion"]
            self.assertEqual(sum(sum(x.values()) for x in confusion.values()), parts["audit"]["n"])
            self.assertEqual(sum(x[k] for k, x in confusion.items()), scores["totals"]["correct"])
            totals = scores["totals"]
            self.assertAlmostEqual(
                totals["matches"] / totals["cited"], scores["citation_precision"]
            )
