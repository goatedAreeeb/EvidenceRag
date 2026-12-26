"""In-memory Okapi BM25 with positive IDF and no learned parameters."""

import heapq
import math
import tomllib
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from ..core import (
    MAX_K,
    TOKENIZER,
    ValidationError,
    fingerprint,
    query_tokens,
    read_limited,
    tokens,
)
from ..ingest.manifest import Dataset

MODEL = "bm25-positive-idf-query-tf-v1"


@dataclass(frozen=True, slots=True)
class Config:
    k1: float
    b: float
    cutoffs: tuple[int, ...]

    def __post_init__(self) -> None:
        if (
            type(self.k1) not in (int, float)
            or not 0 < self.k1 <= 10
            or type(self.b) not in (int, float)
            or not 0 <= self.b <= 1
            or not isinstance(self.cutoffs, tuple)
            or not self.cutoffs
            or any(type(k) is not int or not 1 <= k <= MAX_K for k in self.cutoffs)
            or tuple(sorted(set(self.cutoffs))) != self.cutoffs
        ):
            raise ValidationError("Invalid BM25 parameters or cutoffs.")

    @classmethod
    def load(cls) -> "Config":
        try:
            data = tomllib.loads(read_limited(Path("configs/bm25.toml"), 4096).decode())
            data["cutoffs"] = tuple(data["cutoffs"])
            return cls(**data)
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError("Invalid configs/bm25.toml.") from exc

    @property
    def config_id(self) -> str:
        return fingerprint([MODEL, TOKENIZER, asdict(self)])


@dataclass(frozen=True, slots=True)
class Hit:
    document_id: str
    span_id: str
    score: float


class BM25:
    def __init__(self, dataset: Dataset, config: Config):
        self.config = config
        self.manifest_id = dataset.manifest_id
        self._docs = tuple(dataset.passages.values())
        lengths = [len(tokens(doc.text)) for doc in self._docs]
        self.token_count = sum(lengths)
        if not self.token_count:
            raise ValidationError("Cannot index an empty vocabulary.")
        n = len(lengths)
        avg = self.token_count / n
        self._postings: dict[str, list[tuple[int, float]]] = defaultdict(list)
        for i, passage in enumerate(self._docs):
            norm = config.k1 * (1 - config.b + config.b * lengths[i] / avg)
            for term, tf in Counter(tokens(passage.text)).items():
                weight = tf * (config.k1 + 1) / (tf + norm)
                self._postings[term].append((i, weight))
        self._idf = {
            term: math.log1p((n - len(postings) + 0.5) / (len(postings) + 0.5))
            for term, postings in self._postings.items()
        }

    def metadata(self) -> dict[str, object]:
        return {
            "dataset_manifest_id": self.manifest_id,
            "model_or_policy_id": MODEL,
            "config_id": self.config.config_id,
            "config": asdict(self.config),
            "tokenizer": TOKENIZER,
            "documents": len(self._docs),
            "vocabulary": len(self._idf),
            "tokens": self.token_count,
        }

    def search(self, query: str, k: int) -> list[Hit]:
        if type(k) is not int or not 1 <= k <= self.config.cutoffs[-1]:
            raise ValidationError("Requested result count exceeds the configured range.")
        scores: dict[int, float] = defaultdict(float)
        for term, count in sorted(Counter(query_tokens(query)).items()):
            if term in self._idf:
                idf = self._idf[term] * count
                for i, weight in self._postings[term]:
                    scores[i] += idf * weight
        best = heapq.nsmallest(k, scores, key=lambda i: (-scores[i], self._docs[i].document_id))
        return [Hit(self._docs[i].document_id, self._docs[i].span_id, scores[i]) for i in best]
