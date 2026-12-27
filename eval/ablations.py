"""Research-only comparisons. Diagnostic policies never feed the application."""

import json
from collections import Counter
from dataclasses import replace
from pathlib import Path
from statistics import mean
from time import perf_counter

import torch

from evidencerag.core import fingerprint, tokens
from evidencerag.index.bm25 import BM25, Config
from evidencerag.ingest.manifest import Dataset, Passage, Question, load_dataset
from evidencerag.metrics import latency_ms, score
from evidencerag.retrieval.engine import Engine
from evidencerag.routing.planner import answer
from evidencerag.verify.claims import Verifier

from .assessment import Gold, aggregate, assess


def segmented(data: Dataset, questions: tuple[Question, ...], mode: str) -> dict:
    pieces = {}
    scope = fingerprint([data.manifest_id, mode])
    for p in data.passages.values():
        if mode == "sections":
            parts = [p.title, p.abstract]
        else:
            words = tokens(p.text)
            parts = [" ".join(words[i : i + 96]) for i in range(0, len(words), 96)]
        for i, part in enumerate(parts):
            key = f"{p.document_id}/{i}"
            chunk = Passage.create(scope, key, "", part)
            pieces[chunk.span_id] = chunk
    index = BM25(replace(data, passages=pieces, manifest_id=scope), Config.load())
    times = []
    counts = Counter()
    for q in questions:
        start = perf_counter()
        ranked = list(dict.fromkeys(h.document_id.split("/")[0] for h in index.search(q.text, 20)))
        times.append((perf_counter() - start) * 1000)
        counts.update(score(ranked, q.relevant, (1, 5, 10)))
    return {
        "segments": len(pieces),
        "ms": latency_ms(times),
        "metrics": {k: v / len(questions) for k, v in counts.items()},
    }


def challenges() -> dict:
    raw = json.loads(Path("eval/challenges.json").read_bytes())
    scope = fingerprint(raw)
    passages = [Passage.create(scope, *row) for row in raw["documents"]]
    data = replace(
        load_dataset("fixture"), passages={p.span_id: p for p in passages}, manifest_id=scope
    )
    engine = Engine(data)
    v = Verifier(data, engine.dense.tokenizer)
    hops = []
    for text, first, second in raw["hops"]:
        result = answer(engine, v, text, 4)
        steps = result["trace"]["steps"]
        ids = [[h["document_id"] for h in step["hits"]] for step in steps]
        fixed = [hit.document_id for hit in engine.search(text, "hybrid", 4)]
        hops.append(
            {
                "expected": [first, second],
                "steps": ids,
                "single_search": fixed,
                "both_in_order": first in ids[0] and second in ids[1],
                "bridge": bool(steps[1]["bridge_source"]),
                "both_single": {first, second} <= set(fixed),
            }
        )
    conflicts = []
    for text, positive, negative in raw["conflicts"]:
        card = answer(engine, v, text)["claims"][0]
        sides = {c["document_id"]: c["stance"] for c in card["citations"]}
        conflicts.append(
            {
                "expected": [positive, negative],
                "predicted": card["verdict"],
                "links": sides,
                "exact": sides == {positive: "support", negative: "contradiction"},
            }
        )
    return {"snapshot": scope, "hops": hops, "conflicts": conflicts}


@torch.inference_mode()
def measure(engine: Engine, verifier: Verifier, q: Question, gold: Gold, mode: str) -> dict:
    start = perf_counter()
    if mode in {"hybrid", "dense", "hybrid_4"}:
        method = "dense" if mode == "dense" else "hybrid"
        report = answer(engine, verifier, q.text, 4 if mode == "hybrid_4" else 20, method)
        cards = report["claims"]
        trace = report["trace"]
        label = aggregate([c["verdict"] for c in cards])
        links = {
            (c["document_id"], c["sentence"], c["stance"]) for f in cards for c in f["citations"]
        }
        checked = sum(c["checked"] for c in cards)
        route = trace["route"]
        count = trace["tokens"]
    else:
        hits = engine.search(q.text, "hybrid", 20)
        count = len(tokens(q.text))
        route = "direct"
        if mode == "lexical_proxy":
            # Diagnostic only. Test the unsafe assumption that word overlap implies support.
            picked = verifier.select(q.text, hits)[:1]
            links = {
                (verifier.data.resolve(s.span_id).document_id, s.number, "support") for s in picked
            }
            label = "support" if links else "insufficient"
            checked = 0
        elif mode == "forced_direction":
            finding = verifier.verify(q.text, hits)
            label = finding.verdict
            checked = finding.checked
            links = {(c.document_id, c.sentence, c.stance) for c in finding.citations}
            if label == "insufficient":
                # Force a direction only on abstention. Never export this as evidence.
                fallback = verifier.sentences[hits[0].span_id][0]
                s = next(iter(verifier.select(q.text, hits)), fallback)
                batch = verifier.tokenizer(
                    s.text,
                    q.text,
                    return_tensors="pt",
                    truncation=True,
                    max_length=verifier.policy.max_tokens,
                )
                probs = verifier.model(**batch).logits[0].tolist()
                label = "support" if probs[0] >= probs[2] else "contradiction"
                links = {(verifier.data.resolve(s.span_id).document_id, s.number, label)}
                checked += 1
        else:
            if mode == "word_budget":
                selected = []
                remaining = 512
                for hit in hits:
                    size = len(tokens(verifier.data.resolve(hit.span_id).text))
                    if size <= remaining:
                        selected.append(hit)
                        remaining -= size
                hits = selected
            elif mode != "direct":
                raise ValueError("Unknown ablation")
            finding = verifier.verify(q.text, hits)
            label = finding.verdict
            checked = finding.checked
            links = {(c.document_id, c.sentence, c.stance) for c in finding.citations}
    elapsed = (perf_counter() - start) * 1000
    return {
        **assess(q.query_id, gold, label, links),
        "ms": elapsed,
        "checked": checked,
        "route": route,
        "query_tokens": count,
    }


def context_usage(rankings: list[dict], data: Dataset) -> dict:
    lengths = {p.span_id: len(tokens(p.text)) for p in data.passages.values()}
    return {
        method: mean(
            sum(lengths[h["span_id"]] for h in row["hits"])
            for row in rankings
            if row["strategy"] == method
        )
        for method in ("bm25", "dense", "hybrid", "reranked")
    }
