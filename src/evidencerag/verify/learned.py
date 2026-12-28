"""V2 reranks exact sentences. Inference needs only fixed numeric coefficients."""

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

from ..core import ValidationError, fingerprint, read_limited, unique_fields
from ..index.bm25 import Hit
from ..index.dense import Dense
from .claims import Finding, Verifier, status
from .features import FEATURES, Pair, extract_pairs

MODEL = Path("configs/sentence-v2.json")


def sigmoid(weights: tuple[float, ...], x: tuple[float, ...]) -> float:
    z = weights[0] + sum(w * v for w, v in zip(weights[1:], x, strict=True))
    if not math.isfinite(z):
        raise ValidationError("Non-finite evidence score.")
    return 1 / (1 + math.exp(-max(-60, z)))


@dataclass(frozen=True)
class Ranker:
    relevance: tuple[float, ...]
    support: tuple[float, ...]
    threshold: float

    def __post_init__(self) -> None:
        for coefficients in (self.relevance, self.support):
            if len(coefficients) != len(FEATURES) + 1 or not all(
                type(w) in (float, int) and math.isfinite(w) and abs(w) < 1000 for w in coefficients
            ):
                raise ValidationError("Invalid feature weights.")
        if type(self.threshold) is not float or not 0.05 <= self.threshold <= 0.8:
            raise ValidationError("Invalid V2 threshold.")

    def select(self, pairs: list[Pair]) -> dict[str, tuple[float, Pair]]:
        best = {}
        for pair in pairs:
            p = sigmoid(self.support, pair.values)
            side = "support" if p >= 0.5 else "contradiction"
            score = sigmoid(self.relevance, pair.values) * max(p, 1 - p)
            if score >= self.threshold and (side not in best or score > best[side][0]):
                best[side] = (score, pair)
        return best


class LearnedVerifier(Verifier):
    def __init__(self, base: Verifier, dense: Dense, path: Path = MODEL):
        spec = json.loads(read_limited(path, 16384), object_pairs_hook=unique_fields)
        if (
            spec["format"] != "sentence-v2"
            or tuple(spec["features"]) != FEATURES
            or spec["manifest"] != base.data.manifest_id
            or spec["index"] != dense.index_id
            or spec["base"] != base.policy.identity
        ):
            raise ValidationError("Incompatible V2 configuration.")
        self.ranker = Ranker(tuple(spec["relevance"]), tuple(spec["support"]), spec["threshold"])
        self.base, self.dense = base, dense
        self.data, self.sentences, self.words = base.data, base.sentences, base.words
        self.tokenizer, self.model = base.tokenizer, base.model
        self.policy = replace(
            base.policy,
            version="sentence-v2-" + fingerprint(spec),
            documents=3,
            sentences_per_doc=3,
            min_overlap=0.0,
            min_probability=self.ranker.threshold,
            max_citations_per_side=1,
        )

    def verify(self, claim: str, hits: list[Hit]) -> Finding:
        pairs = extract_pairs(self.base, self.dense, claim, hits)
        best = self.ranker.select(pairs)
        citations = tuple(
            self._citation(claim, pair.sentence, side, score)
            for side, (score, pair) in best.items()
        )
        result = Finding(
            claim,
            status(citations),
            citations[0].confidence if len(best) == 1 else None,
            citations,
            len(pairs),
            "ranked_sentence"
            if best
            else ("below_threshold" if pairs else "no_admissible_sentence"),
        )
        self.validate(result)
        return result
