"""Offline audit of saved held-out rankings and links without loading any model."""

import argparse
import json
import math
import tarfile
from collections import Counter
from pathlib import Path

from evidencerag.assets import asset
from evidencerag.core import ValidationError, sha256
from evidencerag.ingest.manifest import load_dataset
from evidencerag.ingest.sources import read_source


def require(condition: bool) -> None:
    if not condition:
        raise ValidationError("Run failed independent replay")


def audit(folder: Path) -> None:
    data = load_dataset("scifact")
    references = {}
    for line in read_source(data.source)["qrels/test.tsv"].decode().splitlines()[1:]:
        qid, doc, weight = line.split("\t")
        require(weight == "1")
        references.setdefault(qid, set()).add(doc)
    retrieval = json.loads((folder / "retrieval.json").read_bytes())
    verification = json.loads((folder / "assessment.json").read_bytes())
    for result in [retrieval, verification]:
        require(result["split"] == "held-out" and result["dataset_manifest_id"] == data.manifest_id)
        require(
            result["experiment_id"] == folder.name and result["sample_count"] == len(references)
        )
        for filename, digest in result["artifact_hashes"].items():
            require(filename in ("rankings.jsonl", "claims.jsonl"))
            require(sha256((folder / filename).read_bytes()) == digest)

    totals = {name: Counter() for name in retrieval["results"]}
    seen = set()
    n_hits = 0
    for line in (folder / "rankings.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        key, method = row["query_id"], row["strategy"]
        require((key, method) not in seen)
        seen.add((key, method))
        relevant = references[key]
        ranks = []
        ids = set()
        for rank, h in enumerate(row["hits"], 1):
            doc = data.resolve(h["span_id"]).document_id
            require(doc == h["document_id"] and doc not in ids and rank <= 20)
            ids.add(doc)
            n_hits += 1
            if doc in relevant and rank <= 10:
                ranks.append(rank)
        ideal = sum(1 / math.log(i + 2) for i in range(min(10, len(relevant))))
        totals[method]["nDCG@10"] += sum(1 / math.log(r + 1) for r in ranks) / ideal
        totals[method]["MRR@10"] += 1 / min(ranks) if ranks else 0
        totals[method]["Recall@10"] += len(ranks) / len(relevant)
    require(len(seen) == len(totals) * len(references))
    for name, count in totals.items():
        for metric, value in count.items():
            require(
                math.isclose(value / len(references), retrieval["results"][name]["metrics"][metric])
            )

    with tarfile.open(asset("annotations"), "r:gz") as archive:
        gold = {
            str(item["id"]): item["evidence"]
            for item in map(json.loads, archive.extractfile("data/claims_dev.jsonl"))
        }
        sizes = {
            str(item["doc_id"]): len(item["abstract"])
            for item in map(json.loads, archive.extractfile("data/corpus.jsonl"))
        }
    require(set(gold) == set(references))
    modes = {name: Counter() for name in verification["variants"]}
    seen.clear()
    for line in (folder / "claims.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        key, mode = row["id"], row["mode"]
        require((key, mode) not in seen)
        seen.add((key, mode))
        expected = set()
        for doc, rationales in gold[key].items():
            for group in rationales:
                side = {"SUPPORT": "support", "CONTRADICT": "contradiction"}[group["label"]]
                expected.update((doc, i, side) for i in group["sentences"])
        sides = {x[2] for x in expected}
        label = "conflict" if len(sides) > 1 else next(iter(sides), "insufficient")
        require(row["gold"] == label)
        emitted = {tuple(link) for link in row["links"]}
        require(
            all(0 <= i < sizes[doc] and s in {"support", "contradiction"} for doc, i, s in emitted)
        )
        values = {
            "expected": len(expected),
            "matches": len(expected & emitted),
            "cited": len(emitted),
            "correct": int(label == row["prediction"]),
        }
        require(all(row[k] == v for k, v in values.items()))
        modes[mode].update(values)
    require(len(seen) == len(modes) * len(references))
    for name, count in modes.items():
        summary = verification["variants"][name]
        require(all(summary["totals"][k] == v for k, v in count.items()))
        require(math.isclose(summary["accuracy"], count["correct"] / len(references)))
    print(f"Verified {n_hits} ranked links, {len(seen)} claim rows and {len(references)} ID joins.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    audit(parser.parse_args().run)
