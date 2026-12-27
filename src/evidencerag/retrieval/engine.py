"""Independent candidate generation, RRF and query-document joint scoring."""

import math
from collections import defaultdict
from time import perf_counter

import torch

from ..core import ValidationError, query_tokens
from ..index.bm25 import BM25, Config, Hit
from ..index.dense import Dense, Settings, encoder
from ..ingest.manifest import Dataset

STRATEGIES = ("bm25", "dense", "hybrid", "reranked")


def fuse(lexical: list[Hit], semantic: list[Hit], constant: int, budget: int) -> list[Hit]:
    scores: dict[str, float] = defaultdict(float)
    spans: dict[str, str] = {}
    for hits in (lexical, semantic):
        seen = set()
        for rank, hit in enumerate(hits, 1):
            key = hit.document_id
            if key in seen or spans.setdefault(key, hit.span_id) != hit.span_id:
                raise ValidationError("Duplicate or conflicting candidate.")
            seen.add(key)
            scores[key] += 1 / (constant + rank)
    return [
        Hit(key, spans[key], scores[key])
        for key in sorted(scores, key=lambda k: (-scores[k], k))[:budget]
    ]


class Engine:
    def __init__(self, dataset: Dataset, settings: Settings | None = None):
        self.dataset = dataset
        self.settings = settings or Settings.load()
        self.bm25 = BM25(dataset, Config.load())
        self.dense = Dense(dataset, self.settings)
        self.cross = encoder("cross")

    @torch.inference_mode()
    def rerank(self, query: str, candidates: list[Hit]) -> list[Hit]:
        query_tokens(query)
        s = self.settings
        if len(candidates) > s.budget:
            raise ValidationError("Pair budget exceeded.")
        tokenizer = self.dense.tokenizer
        q = tokenizer.encode(
            query, add_special_tokens=False, truncation=True, max_length=s.query_tokens
        )
        ranked = []
        for i in range(0, len(candidates), s.batch_size):
            batch = candidates[i : i + s.batch_size]
            texts = []
            for hit in batch:
                doc = self.dataset.resolve(hit.span_id)
                if doc.document_id != hit.document_id:
                    raise ValidationError("Incorrect passage for candidate.")
                texts.append(doc.text)
            # Explicitly cap each side so a long claim cannot displace the entire passage.
            pairs = tokenizer(
                texts,
                add_special_tokens=False,
                truncation=True,
                max_length=s.pair_tokens - len(q) - 3,
            )
            records = [
                {
                    "input_ids": [
                        tokenizer.cls_token_id,
                        *q,
                        tokenizer.sep_token_id,
                        *p,
                        tokenizer.sep_token_id,
                    ],
                    "token_type_ids": [0] * (len(q) + 2) + [1] * (len(p) + 1),
                }
                for p in pairs.input_ids
            ]
            inputs = tokenizer.pad(records, padding=True, return_tensors="pt", verbose=False)
            scores = self.cross(**inputs).logits[:, 0].tolist()
            for hit, value in zip(batch, scores, strict=True):
                if not math.isfinite(value):
                    raise ValidationError("Invalid cross-encoder score.")
                ranked.append(Hit(hit.document_id, hit.span_id, value))
        return sorted(ranked, key=lambda h: (-h.score, h.document_id))

    def stages(
        self, query: str, budget: int | None = None, stop: str = "reranked"
    ) -> tuple[dict[str, list[Hit]], dict[str, float]]:
        k = self.settings.budget if budget is None else budget
        if stop not in STRATEGIES or type(k) is not int or not 1 <= k <= self.settings.budget:
            raise ValidationError("Unknown strategy or invalid candidate budget.")
        results = {}
        times = {}
        for method in STRATEGIES:
            if stop == "dense" and method == "bm25":
                continue
            start = perf_counter()
            match method:
                case "bm25":
                    hits = self.bm25.search(query, k)
                case "dense":
                    hits = self.dense.search(query, k)
                case "hybrid":
                    hits = fuse(results["bm25"], results["dense"], self.settings.rrf_constant, k)
                case _:
                    hits = self.rerank(query, results["hybrid"])
            results[method] = hits
            times[method] = (perf_counter() - start) * 1000
            if method == stop:
                break
        if "hybrid" in times:
            times["hybrid"] += times["bm25"] + times["dense"]
        if "reranked" in times:
            times["reranked"] += times["hybrid"]
        return results, times

    def search(self, query: str, strategy: str, k: int) -> list[Hit]:
        if type(k) is not int or not 1 <= k <= self.settings.budget:
            raise ValidationError("Invalid top k.")
        return self.stages(query, stop=strategy)[0][strategy][:k]
