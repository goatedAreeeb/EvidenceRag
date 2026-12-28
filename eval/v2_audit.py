"""Score the predeclared V2 internal comparison once per workspace."""

import json
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import torch

from evidencerag.benchmark import _peak_rss_bytes
from evidencerag.core import ValidationError, sha256, tokens
from evidencerag.ingest.manifest import load_dataset
from evidencerag.retrieval.engine import Engine
from evidencerag.verify.claims import Verifier
from evidencerag.verify.learned import MODEL, LearnedVerifier

from .assessment import assess, paired, summarize
from .study import references, save
from .v2_split import SEED, partitions, summary


def main() -> None:
    torch.manual_seed(SEED)
    data = load_dataset("scifact")
    parts = partitions(data)
    spec = json.loads(MODEL.read_bytes())
    if spec["partitions"] != summary(parts) or spec["seed"] != SEED:
        raise ValidationError("Audit group has changed.")
    ids = {k for g in parts["audit"] for k in g}
    qs = tuple(q for q in data.development if q.query_id in ids)
    engine = Engine(data)
    base = Verifier(data, engine.dense.tokenizer)
    learned = LearnedVerifier(base, engine.dense)
    methods = {"v1": base, "v2": learned}
    rows = {name: [] for name in methods}
    out = Path("artifacts/v2-audit")
    out.mkdir()
    gold = references(qs, base, True)
    for i, q in enumerate(qs):
        hits = engine.search(q.text, "hybrid", 20)
        for name in ("v1", "v2") if i % 2 == 0 else ("v2", "v1"):
            start = perf_counter()
            result = methods[name].verify(q.text, hits)
            elapsed = (perf_counter() - start) * 1000
            links = {(c.document_id, c.sentence, c.stance) for c in result.citations}
            rec = assess(q.query_id, gold[q.query_id], result.verdict, links)
            rows[name].append(
                {
                    **rec,
                    "ms": elapsed,
                    "checked": result.checked,
                    "query_tokens": len(tokens(q.text)),
                }
            )
    scores = {name: summarize(records) for name, records in rows.items()}
    deltas = {}
    for field in ("correct", "complete"):
        diffs = {
            a["id"]: b[field] - a[field]
            for a, b in zip(rows["v1"], rows["v2"], strict=True)
            if field == "correct" or a["expected"]
        }
        groups = [[k for k in g if k in diffs] for g in parts["audit"]]
        deltas[field] = paired([g for g in groups if g], diffs, SEED, 2000)
    paths = [
        Path(s)
        for s in (
            "eval/v2_train.py",
            "eval/v2_features.py",
            "eval/v2_audit.py",
            "eval/v2_split.py",
            "src/evidencerag/verify/learned.py",
            "src/evidencerag/verify/features.py",
            "experiments/V2_PROTOCOL.md",
        )
    ]
    record = {
        "seed": SEED,
        "dataset": data.manifest_id,
        "partitions": summary(parts),
        "scores": scores,
        "paired": deltas,
        "draws": 2000,
        "index": engine.dense.index_id,
        "model_sha256": sha256(MODEL.read_bytes()),
        "policies": {k: v.policy.identity for k, v in methods.items()},
        "cpu": platform.processor(),
        "threads": torch.get_num_threads(),
        "python": platform.python_version(),
        "peak_rss_bytes": _peak_rss_bytes(),
        "libraries": {k: version(k) for k in ("numpy", "torch", "transformers", "safetensors")},
        "files": {p.as_posix(): sha256(p.read_text("utf8").encode()) for p in paths},
    }
    save(out / "rows.json", rows)
    save(out / "summary.json", record)
    print(deltas)
    for name, s in scores.items():
        print(name, s["totals"], s["confusion"], s["ms"])


if __name__ == "__main__":
    main()
