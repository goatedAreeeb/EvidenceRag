"""Standardized L2 logistic fits via Newton steps. Use development partitions only."""

import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from evidencerag.core import ValidationError, sha256
from evidencerag.ingest.manifest import load_dataset
from evidencerag.retrieval.engine import Engine
from evidencerag.verify.claims import Verifier
from evidencerag.verify.features import FEATURES, Pair
from evidencerag.verify.learned import Ranker

from .assessment import assess
from .study import references, save
from .v2_features import PATH, key
from .v2_split import SEED, partitions, summary


def fit(xs: list[tuple], labels: list[int]) -> tuple[float, ...]:
    x = np.asarray(xs, dtype=np.float64)
    if set(labels) != {0, 1} or len(x) != len(labels) or not np.isfinite(x).all():
        raise ValidationError("Expected finite rows with two observed classes.")
    center = x.mean(0)
    scale = np.maximum(x.std(0), 0.01)
    matrix = np.column_stack((np.ones(len(x)), (x - center) / scale))
    w = np.zeros(matrix.shape[1])
    penalty = np.eye(len(w)) * 4
    penalty[0, 0] = 0
    for _ in range(60):
        probs = 1 / (1 + np.exp(-np.clip(matrix @ w, -40, 40)))
        h = matrix.T @ ((probs * (1 - probs))[:, None] * matrix) + penalty
        step = np.linalg.solve(h, matrix.T @ (probs - labels) + penalty @ w)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            weights = w[1:] / scale
            return (float(w[0] - center @ weights), *weights.tolist())
    raise ValidationError("Logistic model did not converge.")


def main() -> None:
    data = load_dataset("scifact")
    split = partitions(data)
    ids = {name: sorted(k for g in groups for k in g) for name, groups in split.items()}
    engine = Engine(data)
    base = Verifier(data, engine.dense.tokenizer)
    raw = json.loads(PATH.read_bytes())
    if raw["key"] != key(engine, base, split) or set(raw["rows"]) != set(
        ids["fit"] + ids["calibration"]
    ):
        raise ValidationError("Stale features or unauthorized partition.")
    gold = references(tuple(q for q in data.development if q.query_id in raw["rows"]), base, True)
    rows = {k: [Pair(base.sentences[s][i], tuple(x)) for s, i, x in raw["rows"][k]] for k in gold}
    relevance, stance, xs, positives = [], [], [], []
    for k in ids["fit"]:
        for p in rows[k]:
            s = p.sentence
            doc = data.resolve(s.span_id).document_id
            sides = {side for d, n, side in gold[k].links if d == doc and s.number == n}
            xs.append(p.values)
            relevance.append(int(bool(sides)))
            if len(sides) == 1:
                positives.append(p.values)
                stance.append(int("support" in sides))
    ranker = Ranker(fit(xs, relevance), fit(positives, stance), 0.05)

    def objective(threshold: float) -> tuple[float, float]:
        model = replace(ranker, threshold=threshold)
        correct = matches = cited = expected = 0
        for k in ids["calibration"]:
            best = model.select(rows[k])
            links = {
                (data.resolve(p.sentence.span_id).document_id, p.sentence.number, side)
                for side, (_, p) in best.items()
            }
            pred = next(iter(best), "insufficient") if len(best) < 2 else "conflict"
            rec = assess(k, gold[k], pred, links)
            correct += rec["correct"]
            matches += rec["matches"]
            cited += rec["cited"]
            expected += rec["expected"]
        return (
            (correct / len(ids["calibration"]) + 2 * matches / max(1, cited + expected)) / 2,
            threshold,
        )

    score, threshold = max(objective(i / 40) for i in range(2, 33))
    result = {
        "format": "sentence-v2",
        "features": FEATURES,
        "seed": SEED,
        "manifest": data.manifest_id,
        "base": base.policy.identity,
        "index": engine.dense.index_id,
        "partitions": summary(split),
        "cache_key": raw["key"],
        "feature_sha256": sha256(PATH.read_bytes()),
        "fit_pairs": len(xs),
        "positive_pairs": len(positives),
        "calibration_objective": score,
        **asdict(replace(ranker, threshold=threshold)),
    }
    save(Path("artifacts/sentence-v2.json"), result)
    print(len(xs), len(positives), score, threshold)


if __name__ == "__main__":
    main()
