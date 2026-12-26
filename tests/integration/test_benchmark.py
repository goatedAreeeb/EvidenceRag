import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from evidencerag.benchmark import _evaluate, benchmark
from evidencerag.core import ValidationError, sha256
from evidencerag.index.bm25 import BM25, Config, Hit
from evidencerag.ingest.manifest import load_dataset


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory(dir="."))
        self.root = Path(temp)
        self.enterContext(patch("evidencerag.benchmark.RUNS", self.root))

    def test_pipeline_artifact_contract_and_reproduction(self):
        first, result = benchmark("fixture")
        second, repeat = benchmark("fixture")
        self.assertNotEqual(first, second)
        self.assertEqual(json.loads((first / "result.json").read_bytes()), result)
        self.assertEqual(result["sample_count"], 6)
        self.assertEqual(result["failure_examples"][0]["query_id"], "4")
        self.assertEqual(result["metrics"]["Recall@10"], 5 / 6)
        self.assertEqual(result["metrics"], repeat["metrics"])
        self.assertLessEqual(result["search_ms"]["p50"], result["search_ms"]["p95"])
        self.assertEqual(
            set(result["artifact_hashes"]),
            {"manifest.json", "index.json", "spans.jsonl", "measurements.jsonl", "rankings.jsonl"},
        )
        for name, expected in result["artifact_hashes"].items():
            raw = (first / name).read_bytes()
            self.assertEqual(sha256(raw), expected)
            self.assertNotIn(b"coastal rainfall", raw.lower())
            self.assertNotIn(b"private files", raw.lower())
            if name != "measurements.jsonl":
                self.assertEqual(raw, (second / name).read_bytes())

        data = load_dataset("fixture")
        spans = [json.loads(line) for line in (first / "spans.jsonl").read_bytes().splitlines()]
        self.assertEqual(len(spans), len(data.passages))
        for record in spans:
            p = data.resolve(record["span_id"])
            self.assertEqual(sha256(p.text.encode()), record["sha256"])
        ranks = [json.loads(line) for line in (first / "rankings.jsonl").read_bytes().splitlines()]
        self.assertEqual(tuple(row["query_id"] for row in ranks), data.split.development_ids)
        for row in ranks:
            for hit in row["hits"]:
                self.assertEqual(data.resolve(hit["span_id"]).document_id, hit["document_id"])

    def test_failed_evaluation_does_not_publish(self):
        with patch.object(BM25, "search", side_effect=OSError), self.assertRaises(OSError):
            benchmark("fixture")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_wrong_document_mapping_rejected(self):
        dataset = load_dataset("fixture")
        span_id = next(iter(dataset.passages))
        with (
            patch.object(BM25, "search", return_value=[Hit("foreign", span_id, 2.0)]),
            self.assertRaisesRegex(ValidationError, "does not belong"),
        ):
            benchmark("fixture")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_index_and_qrels_must_match(self):
        data = load_dataset("fixture")
        with self.assertRaisesRegex(ValidationError, "different datasets"):
            _evaluate(replace(data, manifest_id="other"), BM25(data, Config.load()), self.root)
