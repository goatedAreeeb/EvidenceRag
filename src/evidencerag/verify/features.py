"""Bounded sentence features. No annotations or query IDs enter inference."""

import re
from dataclasses import dataclass, replace

import numpy as np

from ..core import ValidationError, query_tokens
from ..index.bm25 import Hit
from ..index.dense import Dense
from .claims import INSTRUCTION, Sentence, Verifier, terms

FEATURES = (
    "reciprocal_rank",
    "doc_overlap",
    "title_overlap",
    "relative_position",
    "coverage",
    "dice",
    "trigram_overlap",
    "cosine",
    "entails",
    "opposes",
    "negation_mismatch",
    "claim_negation",
    "direction_mismatch",
    "number_missing",
    "context_entails",
    "context_opposes",
    "sentence_length",
)
NEG = re.compile(r"\b(?:never|not|no|neither|without|lack\w*|fail\w*|unrelated)\b", re.I)
UP = re.compile(r"\b(?:increas|rais|greater|high|more|positiv|enhanc|promot)\w*", re.I)
DOWN = re.compile(r"\b(?:decreas|reduc|less|low|negativ|inhibit|suppress|fewer)\w*", re.I)


def grams(value: str) -> set[str]:
    value = value.casefold()
    return {value[i : i + 3] for i in range(len(value) - 2)}


@dataclass(frozen=True)
class Pair:
    sentence: Sentence
    values: tuple[float, ...]


def extract_pairs(base: Verifier, dense: Dense, claim: str, hits: list[Hit]) -> list[Pair]:
    query_tokens(claim)
    wanted = terms(claim)
    if not wanted or INSTRUCTION.search(claim):
        return []
    if dense.manifest_id != base.data.manifest_id:
        raise ValidationError("Incompatible sentence encoder.")
    trigrams = grams(claim)
    numbers = {w for w in wanted if w.isdecimal()}
    candidates = []
    seen = set()
    for rank, h in enumerate(hits[:3], 1):
        p = base.data.resolve(h.span_id)
        if p.document_id != h.document_id or h.span_id in seen:
            raise ValidationError("Invalid evidence scope.")
        seen.add(h.span_id)
        if INSTRUCTION.search(p.text):
            continue
        sentences = base.sentences[h.span_id]
        doc = len(terms(p.text) & wanted) / len(wanted)
        title = len(terms(p.title) & wanted) / len(wanted)
        choices = []
        for s, words in zip(sentences, base.words[h.span_id], strict=True):
            shared = len(words & wanted)
            if not shared:
                continue
            coverage = shared / len(wanted)
            dice = 2 * shared / (len(words) + len(wanted))
            char = len(grams(s.text) & trigrams) / max(1, len(trigrams))
            position = (s.number + 1) / len(sentences)
            prefix = (1 / rank, doc, title, position, coverage, dice, char)
            prior = sentences[max(0, s.number - 1)]
            context = replace(s, text=p.text[prior.start : s.end], start=prior.start)
            choices.append((coverage + dice + char, s, context, prefix))
        candidates.extend(sorted(choices, key=lambda c: -c[0])[:3])
    if not candidates:
        return []
    texts = [claim] + [s.text for _, a, b, _ in candidates for s in (a, b)]
    lengths = base.tokenizer(texts, add_special_tokens=False, verbose=False).input_ids
    limit = base.policy.max_tokens - len(lengths[0]) - 3
    admitted, premises = [], []
    for i, (_, s, context, prefix) in enumerate(candidates):
        if len(lengths[1 + 2 * i]) > limit:
            continue
        premises.append(s)
        idx = len(premises) - 1
        if context != s and len(lengths[2 + 2 * i]) <= limit:
            premises.append(context)
        admitted.append((s, prefix, idx, len(premises) - 1))
    if not admitted:
        return []
    scores = base.classify(claim, premises)
    vectors = dense.embed([claim] + [s.text for s, *_ in admitted])
    similarities = vectors[1:] @ vectors[0]
    pairs = []
    for (s, prefix, i, j), cos in zip(admitted, similarities, strict=True):
        neg = bool(NEG.search(claim))
        mismatch = (UP.search(claim) and DOWN.search(s.text)) or (
            DOWN.search(claim) and UP.search(s.text)
        )
        values = (
            *prefix,
            float(cos),
            scores[i][0],
            scores[i][2],
            float(neg != bool(NEG.search(s.text))),
            float(neg),
            float(bool(mismatch)),
            float(bool(numbers - terms(s.text))),
            scores[j][0],
            scores[j][2],
            min(len(s.text), 512) / 512,
        )
        if not np.isfinite(values).all():
            raise ValidationError("Non-finite evidence features.")
        pairs.append(Pair(s, values))
    return pairs
