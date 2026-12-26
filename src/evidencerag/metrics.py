"""Binary BEIR document relevance. Unjudged documents receive zero gain."""

import math
from collections.abc import Sequence

from .core import ValidationError


def score(
    ranked: Sequence[str], relevant: frozenset[str], cutoffs: tuple[int, ...]
) -> dict[str, float]:
    if not relevant or len(set(ranked)) != len(ranked):
        raise ValidationError("Expected positive judgments and unique ranked document IDs.")
    matches = [i for i, doc_id in enumerate(ranked, start=1) if doc_id in relevant]
    result = {}
    for k in cutoffs:
        found = [rank for rank in matches if rank <= k]
        dcg = sum(1 / math.log2(r + 1) for r in found)
        ideal = sum(1 / math.log2(r + 1) for r in range(1, min(len(relevant), k) + 1))
        result[f"Recall@{k}"] = len(found) / len(relevant)
        result[f"nDCG@{k}"] = dcg / ideal
        result[f"MRR@{k}"] = 1 / found[0] if found else 0.0
    return result


def latency_ms(samples: Sequence[float]) -> dict[str, float]:
    if not samples:
        raise ValidationError("No latency samples.")
    ordered = sorted(samples)
    return {f"p{p}": ordered[math.ceil(p * len(samples) / 100) - 1] for p in (50, 95)}
