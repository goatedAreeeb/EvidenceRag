"""Explicit preregistration and isolated evaluation of the frozen scientific pipeline."""

import argparse
import json
import tarfile
from collections import Counter
from pathlib import Path
from time import perf_counter

import torch

from evidencerag.assets import asset
from evidencerag.benchmark import RUNS, _peak_rss_bytes
from evidencerag.core import ValidationError, encode, fingerprint, sha256
from evidencerag.ingest.manifest import Dataset, Question, _judgments, _records, load_dataset
from evidencerag.ingest.sources import read_source
from evidencerag.retrieval.engine import Engine
from evidencerag.verify.claims import Policy, Verifier

from .ablations import challenges, context_usage, measure, segmented
from .assessment import Gold, annotation, clusters, paired, summarize
from .compare import compare

LOCK = Path("configs/study.json")
SEED = 20261227
DRAWS = 2000
MODES = (
    "hybrid",
    "dense",
    "hybrid_4",
    "direct",
    "word_budget",
    "lexical_proxy",
    "forced_direction",
)


def protocol(data: Dataset) -> dict:
    files = [
        *Path("src/evidencerag").rglob("*.py"),
        *Path("eval").glob("*.py"),
        Path("eval/challenges.json"),
        Path("requirements-research.txt"),
        *Path("data/manifests").glob("*.json"),
        *(Path("configs") / s for s in ["retrieval.json", "verification.json", "bm25.toml"]),
    ]
    return {
        "version": "scifact-study-v1",
        "seed": SEED,
        "draws": DRAWS,
        "dataset_manifest_id": data.manifest_id,
        "held_out_ids_sha256": data.split.held_out_ids_sha256,
        "n": data.split.test_count,
        "verification_id": Policy.load().identity,
        "modes": list(MODES),
        "primary": (
            "Hybrid minus dense paired nDCG@10 and exact claim accuracy. Both lower 95% bounds "
            "must exceed 0, with hybrid P95 below 1000 ms. "
            "Otherwise improvement is not established."
        ),
        "groups": "Connected components sharing qrel doc or token multiset Dice >=0.90",
        "files": {p.as_posix(): sha256(p.read_text("utf8").encode()) for p in sorted(files)},
    }


def questions(data: Dataset) -> tuple[Question, ...]:
    files = read_source(data.source)
    texts = {qid: text for qid, _, text in _records(files["queries.jsonl"], corpus=False)}
    labels = _judgments(
        files["qrels/test.tsv"], set(texts), {p.document_id for p in data.passages.values()}
    )
    split = data.split
    if (
        len(labels) != split.test_count
        or fingerprint(sorted(labels)) != split.held_out_ids_sha256
        or set(labels).intersection((*split.development_ids, *split.excluded_train_ids))
    ):
        raise ValidationError("Invalid test membership")
    return tuple(Question(qid, texts[qid], frozenset(labels[qid])) for qid in sorted(labels))


def references(qs: tuple[Question, ...], verifier: Verifier, preview: bool) -> dict[str, Gold]:
    name = "data/claims_train.jsonl" if preview else "data/claims_dev.jsonl"
    lengths = {
        p.document_id: len(verifier.sentences[p.span_id]) for p in verifier.data.passages.values()
    }
    with tarfile.open(asset("annotations"), "r:gz") as archive:
        stream = archive.extractfile(name)
        if stream is None:
            raise ValidationError("Missing independent labels")
        records = [json.loads(line) for line in stream]
    labels = {str(item["id"]): item for item in records}
    if len(labels) != len(records) or (not preview and set(labels) != {q.query_id for q in qs}):
        raise ValidationError("Label membership differs")
    result = {}
    for q in qs:
        row = labels[q.query_id]
        if row["claim"].split() != q.text.split():
            raise ValidationError("Claim alignment failed for ID " + q.query_id)
        result[q.query_id] = annotation(row["evidence"], lengths)
    return result


def save(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(value, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def run(data: Dataset, preview: bool) -> None:
    start = perf_counter()
    torch.manual_seed(SEED)
    qs = data.development[:8] if preview else questions(data)
    engine = Engine(data)
    verifier = Verifier(data, engine.dense.tokenizer)
    gold = references(qs, verifier, preview)
    print(f"Aligned {len(gold)} records", flush=True)
    result = compare(engine, qs, "preview" if preview else "held-out")
    folder = RUNS / result["experiment_id"]
    rankings = [json.loads(line) for line in (folder / "rankings.jsonl").read_bytes().splitlines()]
    groups = clusters(qs)
    rank = {(row["query_id"], row["strategy"]): row["metrics"]["nDCG@10"] for row in rankings}
    retrieval = paired(
        groups,
        {q.query_id: rank[q.query_id, "hybrid"] - rank[q.query_id, "dense"] for q in qs},
        SEED,
        DRAWS,
    )
    variants = {}
    scores = {}
    detail = folder / "claims.jsonl"
    with detail.open("xb") as stream:
        for mode in MODES:
            rows = []
            for q in qs:
                row = measure(engine, verifier, q, gold[q.query_id], mode)
                rows.append(row)
                stream.write(encode({"mode": mode, **row}))
            scores[mode] = {x["id"]: x["correct"] for x in rows}
            variants[mode] = {**summarize(rows), "routes": dict(Counter(x["route"] for x in rows))}
            print(mode, variants[mode]["accuracy"], variants[mode]["ms"], flush=True)
    accuracy = paired(
        groups, {qid: v - scores["dense"][qid] for qid, v in scores["hybrid"].items()}, SEED, DRAWS
    )
    passed = (
        retrieval["p025"] > 0 and accuracy["p025"] > 0 and variants["hybrid"]["ms"]["p95"] < 1000
    )
    report = {
        "project": "EvidenceRAG",
        "experiment_id": result["experiment_id"],
        "split": result["split"],
        "dataset_manifest_id": data.manifest_id,
        "protocol_id": fingerprint(protocol(data)),
        "split_id": result["split_id"],
        "verification_id": verifier.policy.identity,
        "config_id": result["config_id"],
        "seed": SEED,
        "draws": DRAWS,
        "sample_count": len(qs),
        "segmentation": {m: segmented(data, qs, m) for m in ("sections", "fixed_96")},
        "variants": variants,
        "mean_retrieved_tokens": context_usage(rankings, data),
        "generated_model_tokens": 0,
        "paired": {"ndcg10": retrieval, "accuracy": accuracy},
        "primary_passed": passed,
        "challenges": challenges(),
        "artifact_hashes": {"claims.jsonl": sha256(detail.read_bytes())},
        "wall_seconds": perf_counter() - start,
        "peak_process_rss_bytes": _peak_rss_bytes(),
    }
    save(folder / "assessment.json", report)
    save(folder / "retrieval.json", result)
    print("Report directory", folder, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=("preview", "freeze", "evaluate"))
    args = cli.parse_args()
    data = load_dataset("scifact")
    if args.action == "freeze":
        save(LOCK, protocol(data))
    elif args.action == "preview":
        run(data, True)
    else:
        if protocol(data) != json.loads(LOCK.read_bytes()):
            raise SystemExit("Frozen study mismatch. Restore the preregistered commit.")
        run(data, False)
