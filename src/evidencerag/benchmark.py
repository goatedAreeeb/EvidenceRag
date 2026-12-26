"""Run a development benchmark and atomically publish a local, text-free audit trail."""

import os
import platform
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import suppress
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .core import ValidationError, encode, fingerprint, query_tokens, sha256
from .index.bm25 import BM25, MODEL, Config
from .ingest.manifest import Dataset, load_dataset
from .metrics import latency_ms, score

RUNS = Path("artifacts/runs")


def _source_revision() -> dict[str, str | None]:
    files = [
        *sorted(Path("src/evidencerag").rglob("*.py")),
        Path("pyproject.toml"),
        Path("uv.lock"),
    ]
    digest = fingerprint({p.as_posix(): sha256(p.read_bytes()) for p in files})
    commit = None
    if Path(".git").exists():
        with suppress(OSError, subprocess.SubprocessError):
            commit = subprocess.check_output(
                ["git", "rev-parse", "--verify", "HEAD"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=3,
            ).strip()
    return {"git_commit": commit, "code_sha256": digest}


def _peak_rss_bytes() -> int | None:
    """Process high-water mark, including interpreter and all pipeline stages."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t),
                ("remaining", ctypes.c_size_t * 7),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if ctypes.windll.psapi.GetProcessMemoryInfo(
            wintypes.HANDLE(-1), ctypes.byref(counters), counters.cb
        ):
            return counters.peak
    elif sys.platform in ("linux", "darwin"):
        import resource

        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return rss if sys.platform == "darwin" else rss * 1024
    return None


def _evaluate(dataset: Dataset, index: BM25, folder: Path) -> dict[str, object]:
    if dataset.manifest_id != index.manifest_id:
        raise ValidationError("Index and qrels refer to different datasets.")
    cutoffs = index.config.cutoffs
    budget = cutoffs[-1]
    totals: Counter[str] = Counter()
    latencies = []
    failures = []
    token_count = 0
    with (
        (folder / "rankings.jsonl").open("xb") as rankings,
        (folder / "measurements.jsonl").open("xb") as measurements,
    ):
        for query in dataset.development:
            start = time.perf_counter_ns()
            hits = index.search(query.text, budget)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            latencies.append(elapsed)
            token_count += len(query_tokens(query.text))
            if any(dataset.resolve(h.span_id).document_id != h.document_id for h in hits):
                raise ValidationError("Ranked span does not belong to the returned document.")
            ranked = [hit.document_id for hit in hits]
            metrics = score(ranked, query.relevant, cutoffs)
            totals.update(metrics)
            rankings.write(encode({"query_id": query.query_id, "hits": [asdict(h) for h in hits]}))
            measurements.write(
                encode({"query_id": query.query_id, "search_ms": elapsed, "metrics": metrics})
            )
            if missing := query.relevant.difference(ranked):
                failures.append(
                    {
                        "query_id": query.query_id,
                        "top_document": ranked[0] if ranked else None,
                        "missing_documents": sorted(missing),
                        "reason": "incomplete_recall" if ranked else "no_hits",
                    }
                )
    n = len(latencies)
    return {
        "sample_count": n,
        "metrics": {key: value / n for key, value in totals.items()},
        "search_ms": latency_ms(latencies),
        "query_tokens": token_count,
        "queries_below_full_recall_at_budget": len(failures),
        "failure_examples": failures[:3],
    }


def benchmark(name: str) -> tuple[Path, dict[str, object]]:
    config = Config.load()
    version = _source_revision()
    started = datetime.now(UTC)
    start = time.perf_counter()
    dataset = load_dataset(name)
    parsed = time.perf_counter()
    index = BM25(dataset, config)
    indexed = time.perf_counter()
    split_id = fingerprint([dataset.manifest_id, asdict(dataset.split)])
    run_id = f"{name}-{started.strftime('%Y%m%dT%H%M%S%fZ')}-{config.config_id[:10]}"
    root = RUNS
    if not root.resolve().is_relative_to(Path.cwd()):
        raise ValidationError("Artifact root must stay within the project.")
    root.mkdir(parents=True, exist_ok=True)
    output = root / run_id
    with tempfile.TemporaryDirectory(dir=root) as temp:
        folder = Path(temp) / "run"
        folder.mkdir()
        (folder / "manifest.json").write_bytes(encode(dataset.manifest()))
        (folder / "index.json").write_bytes(encode(index.metadata()))
        with (folder / "spans.jsonl").open("xb") as stream:
            for passage in dataset.passages.values():
                stream.write(encode(passage.record(dataset.source)))
        evaluation = _evaluate(dataset, index, folder)
        hashes = {p.name: sha256(p.read_bytes()) for p in folder.iterdir()}
        elapsed = time.perf_counter() - start
        result = {
            "project": "EvidenceRAG",
            "experiment_id": run_id,
            "started_utc": started.isoformat(),
            **version,
            "dataset": name,
            "dataset_manifest_id": dataset.manifest_id,
            "split": "development",
            "split_id": split_id,
            "config_id": config.config_id,
            "model_or_policy_id": MODEL,
            "seed": None,
            "environment": {"python": platform.python_version(), "platform": platform.platform()},
            "hardware": {
                "cpu": platform.processor() or platform.machine(),
                "logical_cpus": os.cpu_count(),
                "device": "cpu",
                "workers": 1,
            },
            "timing_ms": {
                "ingest": (parsed - start) * 1000,
                "index_build": (indexed - parsed) * 1000,
                "pipeline_through_hashing": elapsed * 1000,
            },
            "peak_process_rss_bytes": _peak_rss_bytes(),
            **evaluation,
            "artifact_hashes": hashes,
            "limitations": [
                "Development only. Relevance is not entailment.",
                "Deterministic lexical scoring. No training or random sampling.",
                "Single-process search times exclude indexing, scoring against qrels and I/O.",
            ],
        }
        (folder / "result.json").write_bytes(encode(result))
        folder.rename(output)
    return output, result
