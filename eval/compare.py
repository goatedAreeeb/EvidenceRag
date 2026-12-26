"""Matched-budget comparison. Store no source or query text in the run."""

import json
import platform
import tempfile
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import torch
import transformers

from evidencerag.assets import ASSETS
from evidencerag.benchmark import RUNS, _peak_rss_bytes, _source_revision
from evidencerag.core import encode, fingerprint, sha256
from evidencerag.ingest.manifest import Question, load_dataset
from evidencerag.metrics import latency_ms, score
from evidencerag.retrieval.engine import STRATEGIES, Engine


def compare(engine: Engine, questions: tuple[Question, ...], split: str) -> dict:
    if split == "development" and questions != engine.dataset.development:
        raise ValueError("Wrong development membership")
    if split == "held-out" and set(q.query_id for q in questions).intersection(
        engine.dataset.split.development_ids
    ):
        raise ValueError("Protected membership overlap")
    counts = {s: Counter() for s in STRATEGIES}
    times = {s: [] for s in STRATEGIES}
    failures = {s: [] for s in STRATEGIES}
    per_query = {s: [] for s in STRATEGIES}
    now = datetime.now(UTC)
    start = perf_counter()
    run_id = f"compare-{split}-{now.strftime('%Y%m%dT%H%M%S%fZ')}"
    RUNS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RUNS) as tmp:
        folder = Path(tmp) / "run"
        folder.mkdir()
        path = folder / "rankings.jsonl"
        with path.open("xb") as stream:
            for i, q in enumerate(questions, 1):
                ranks, ms = engine.stages(q.text)
                for method, hits in ranks.items():
                    ids = [h.document_id for h in hits]
                    if any(
                        engine.dataset.resolve(h.span_id).document_id != h.document_id for h in hits
                    ):
                        raise ValueError("Broken candidate provenance")
                    vals = score(ids, q.relevant, engine.settings.cutoffs)
                    counts[method].update(vals)
                    per_query[method].append(vals["nDCG@10"])
                    times[method].append(ms[method])
                    if not q.relevant.intersection(ids):
                        failures[method].append(q.query_id)
                    stream.write(
                        encode(
                            {
                                "query_id": q.query_id,
                                "strategy": method,
                                "search_ms": ms[method],
                                "metrics": vals,
                                "hits": [asdict(h) for h in hits],
                            }
                        )
                    )
                if i % 100 == 0:
                    print(f"Scored {i}/{len(questions)}", flush=True)
        summary = {
            "experiment_id": run_id,
            "project": "EvidenceRAG",
            "started_utc": now.isoformat(),
            **_source_revision(),
            "runner_sha256": sha256(Path(__file__).read_bytes()),
            "dataset_manifest_id": engine.dataset.manifest_id,
            "split": split,
            "split_id": fingerprint([[q.query_id, sorted(q.relevant)] for q in questions]),
            "config_id": engine.settings.identity,
            "settings": asdict(engine.settings),
            "lexical": engine.bm25.metadata(),
            "model_or_policy_id": ASSETS,
            "index_id": engine.dense.index_id,
            "index_sha256": engine.dense.matrix_sha256,
            "environment": {
                "python": platform.python_version(),
                "torch": torch.__version__,
                "transformers": transformers.__version__,
                "os": platform.platform(),
            },
            "hardware": platform.processor(),
            "sample_count": len(questions),
            "seed": None,
            "wall_seconds": perf_counter() - start,
            "peak_process_rss_bytes": _peak_rss_bytes(),
            "artifact_hashes": {"rankings.jsonl": sha256(path.read_bytes())},
            "limitations": [
                "Sequential search with prebuilt index.",
                "Document relevance only.",
                "Fusion uses two independent lists. Pair scorer sees truncated text.",
            ],
            "results": {},
        }
        for method in STRATEGIES:
            summary["results"][method] = {
                "metrics": {k: v / len(questions) for k, v in counts[method].items()},
                "ms": latency_ms(times[method]),
                "misses": len(failures[method]),
                "failure_examples": failures[method][:3] if split == "development" else [],
                "rescued_bm25_misses": len(set(failures["bm25"]) - set(failures[method])),
            }
        (folder / "result.json").write_bytes(encode(summary))
        folder.rename(RUNS / run_id)
    print(
        run_id,
        json.dumps({s: (v["metrics"]["nDCG@10"], v["ms"]) for s, v in summary["results"].items()}),
    )
    return summary


if __name__ == "__main__":
    data = load_dataset("scifact")
    compare(Engine(data), data.development, "development")
