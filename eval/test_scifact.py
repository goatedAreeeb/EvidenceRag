"""Opt-in local reproduction. Requires the pinned ZIP, never fetches data."""

import csv
import json
import math
import unittest
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from evidencerag.benchmark import benchmark
from evidencerag.core import sha256
from evidencerag.ingest.sources import Source, read_source


class SciFactReplay(unittest.TestCase):
    def test_reproduce_development_ranking(self):
        reference = json.loads(Path("experiments/scifact-bm25.json").read_bytes())
        folder, result = benchmark("scifact")
        for key in ("dataset_manifest_id", "split_id", "config_id", "sample_count", "metrics"):
            self.assertEqual(result[key], reference[key], key)
        for name, digest in result["artifact_hashes"].items():
            self.assertEqual(sha256((folder / name).read_bytes()), digest, name)
            # Scores use platform libm. Compare ordered IDs independently of float encodings.
            if name not in {"measurements.jsonl", "rankings.jsonl"}:
                self.assertEqual(digest, reference["artifact_hashes"][name], name)

        files = read_source(Source.load("scifact"))
        qrels = defaultdict(set)
        for row in csv.DictReader(files["qrels/train.tsv"].decode().splitlines(), delimiter="\t"):
            qrels[row["query-id"]].add(row["corpus-id"])
        held = {
            row["query-id"]
            for row in csv.DictReader(files["qrels/test.tsv"].decode().splitlines(), delimiter="\t")
        }
        split = json.loads((folder / "manifest.json").read_bytes())["split"]
        ids = split["development_ids"]
        self.assertEqual(len(ids), 743)
        self.assertEqual(set(ids), set(qrels) - set(split["excluded_train_ids"]))
        self.assertTrue(held.isdisjoint(ids))

        documents = {
            row["_id"]: f"{row['title']}\n{row['text']}"
            for row in map(json.loads, files["corpus.jsonl"].splitlines())
        }
        spans = {}
        for entry in map(json.loads, (folder / "spans.jsonl").read_bytes().splitlines()):
            text = documents[entry["document_id"]]
            self.assertEqual(sha256(text.encode()), entry["sha256"])
            self.assertEqual(entry["end"], len(text))
            spans[entry["span_id"]] = entry["document_id"]
        self.assertEqual(len(spans), 5183)
        self.assertEqual(set(documents), set(spans.values()))

        # Recompute all cutoffs directly from persisted hits and upstream binary judgments.
        rows = list(map(json.loads, (folder / "rankings.jsonl").read_bytes().splitlines()))
        self.assertEqual([row["query_id"] for row in rows], ids)
        scores = defaultdict(list)
        ordered_ids = []
        for row in rows:
            truth = qrels[row["query_id"]]
            hits = row["hits"]
            self.assertLessEqual(len(hits), 50)
            self.assertEqual(hits, sorted(hits, key=lambda h: (-h["score"], h["document_id"])))
            ranked = [spans[h["span_id"]] for h in hits]
            self.assertEqual(ranked, [h["document_id"] for h in hits])
            self.assertEqual(len(ranked), len(set(ranked)))
            ordered_ids.append([row["query_id"], ranked])
            for k in (1, 5, 10, 50):
                mask = [doc in truth for doc in ranked[:k]]
                scores[f"Recall@{k}"].append(sum(mask) / len(truth))
                scores[f"MRR@{k}"].append(1 / (1 + mask.index(True)) if any(mask) else 0)
                weights = [1 / math.log2(i + 2) for i in range(k)]
                dcg = sum(w for i, w in enumerate(weights[: len(mask)]) if mask[i])
                scores[f"nDCG@{k}"].append(dcg / sum(weights[: len(truth)]))
        for key, values in scores.items():
            self.assertAlmostEqual(fmean(values), result["metrics"][key], places=12)
        digest = sha256(json.dumps(ordered_ids, separators=(",", ":")).encode())
        self.assertEqual(digest, reference["ordered_ids_sha256"])
        print(f"Verified {folder.as_posix()} against original train qrels.")
