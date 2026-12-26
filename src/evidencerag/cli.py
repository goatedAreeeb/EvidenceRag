"""Local retrieval commands. Run from the repository root."""

import argparse
import json
import sys
from dataclasses import asdict

from .benchmark import benchmark
from .core import MAX_QUERY, ValidationError
from .index.bm25 import BM25, Config
from .ingest.manifest import load_dataset
from .ingest.sources import fetch


def run(args: argparse.Namespace) -> dict[str, object]:
    if args.command == "fetch":
        return {"dataset": "scifact", "verified_sha256": fetch().archive_sha256}
    if args.command == "benchmark":
        path, result = benchmark(args.dataset)
        return {
            "result": (path / "result.json").as_posix(),
            "dataset": args.dataset,
            "split": result["split"],
            "sample_count": result["sample_count"],
            "metrics": result["metrics"],
            "search_ms": result["search_ms"],
        }
    dataset = load_dataset(args.dataset)
    if args.command == "resolve":
        passage = dataset.resolve(args.span_id)
        return {**passage.record(dataset.source), "text": passage.text}
    try:
        k = int(args.k)
    except ValueError as exc:
        raise ValidationError("Expected integer top-k.") from exc
    line = sys.stdin.readline(MAX_QUERY + 2).removesuffix("\n")
    hits = BM25(dataset, Config.load()).search(line, k)
    return {
        "dataset_manifest_id": dataset.manifest_id,
        "status": "retrieved" if hits else "no_matches",
        "hits": [asdict(hit) for hit in hits],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="verify or explicitly download the pinned SciFact archive")
    for command, description in (
        ("search", "rank documents for one query line from stdin"),
        ("resolve", "print the exact local text of a retrieved passage"),
        ("benchmark", "evaluate frozen development qrels and save a new run"),
    ):
        sub = commands.add_parser(command, help=description)
        sub.add_argument("--dataset", choices=("fixture", "scifact"), default="fixture")
        if command == "search":
            sub.add_argument("--k", default="5")
        if command == "resolve":
            sub.add_argument("span_id")
    try:
        result = run(parser.parse_args())
    except (OSError, ValidationError) as exc:
        message = (
            str(exc) if isinstance(exc, ValidationError) else "Check project files and access."
        )
        print(
            json.dumps({"error": {"code": type(exc).__name__, "message": message}}), file=sys.stderr
        )
        return 1
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0
