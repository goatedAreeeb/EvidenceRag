"""Use original sentence boundaries but never the verdict labels during inference."""

import json
import re
import tarfile
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import torch

from ..assets import ASSETS, asset
from ..core import ValidationError, fingerprint, query_tokens, sha256, tokens
from ..index.bm25 import Hit
from ..index.dense import encoder
from ..ingest.manifest import Dataset, Passage

STOP = frozenset(
    [
        "the",
        "a",
        "an",
        "in",
        "of",
        "to",
        "for",
        "by",
        "it",
        "on",
        "and",
        "or",
        "is",
        "was",
        "were",
        "are",
        "be",
        "with",
        "at",
        "this",
        "that",
        "these",
        "those",
        "from",
        "can",
        "could",
        "has",
        "have",
        "do",
        "does",
        "did",
        "not",
        "no",
    ]
)
INSTRUCTION = re.compile(
    r"\b(ignore (?:all |the )?(?:previous|prior)|system prompt|reveal private|"
    r"developer message|override instructions|execute command)\b",
    re.I,
)
LABELS = ("support", "insufficient", "contradiction")


def terms(text: str) -> set[str]:
    return set(tokens(text)) - STOP


@dataclass(frozen=True)
class Policy:
    version: str
    documents: int
    sentences_per_doc: int
    max_tokens: int
    min_overlap: float
    min_probability: float
    max_citations_per_side: int

    @classmethod
    def load(cls) -> "Policy":
        p = cls(**json.loads(Path("configs/verification.json").read_bytes()))
        if not (
            1 <= p.documents <= 10
            and 1 <= p.sentences_per_doc <= 3
            and 16 <= p.max_tokens <= 512
            and 0 < p.min_overlap <= 1
            and 0.5 < p.min_probability <= 1
            and 1 <= p.max_citations_per_side <= 4
        ):
            raise ValidationError("Unsafe verification budget.")
        return p

    @property
    def identity(self) -> str:
        return fingerprint([ASSETS["nli"], asdict(self)])


@dataclass(frozen=True)
class Sentence:
    span_id: str
    number: int
    start: int
    end: int
    text: str


def align(p: Passage, sentences: list[str]) -> tuple[Sentence, ...]:
    """Map upstream boundaries onto exact source substrings, including internal whitespace."""
    matches = list(re.finditer(r"\S+", p.abstract))
    offset = len(p.title) + 1
    result = []
    pos = 0
    for i, s in enumerate(sentences):
        words = s.split()
        group = matches[pos : pos + len(words)]
        if not words or [m.group() for m in group] != words:
            raise ValidationError("Sentence alignment mismatch.")
        start, end = offset + group[0].start(), offset + group[-1].end()
        result.append(Sentence(p.span_id, i, start, end, p.text[start:end]))
        pos += len(words)
    if pos != len(matches):
        raise ValidationError("Incomplete sentence coverage.")
    return tuple(result)


def boundaries(dataset: Dataset) -> dict[str, tuple[Sentence, ...]]:
    if dataset.source.name == "fixture":
        return {
            p.span_id: align(p, re.split(r"(?<=[.!?])\s+", p.abstract))
            for p in dataset.passages.values()
        }
    docs = {p.document_id: p for p in dataset.passages.values()}
    result = {}
    with tarfile.open(asset("annotations"), "r:gz") as archive:
        stream = archive.extractfile("data/corpus.jsonl")
        if stream is None:
            raise ValidationError("Missing sentence metadata.")
        for raw in stream:
            row = json.loads(raw)
            p = docs[str(row["doc_id"])]
            result[p.span_id] = align(p, row["abstract"])
    if result.keys() != dataset.passages.keys():
        raise ValidationError("Incomplete source coverage.")
    return result


@dataclass(frozen=True)
class Citation:
    citation_id: str
    span_id: str
    document_id: str
    sentence: int
    start: int
    end: int
    quote: str
    quote_sha256: str
    source: str
    stance: str
    confidence: float


@dataclass(frozen=True)
class Finding:
    claim: str
    verdict: str
    confidence: float | None
    citations: tuple[Citation, ...]
    checked: int
    reason: str


def status(citations: tuple[Citation, ...]) -> str:
    sides = {c.stance for c in citations}
    if len(sides) > 1:
        return "conflict"
    return next(iter(sides), "insufficient")


class Verifier:
    def __init__(self, dataset: Dataset, tokenizer, policy: Policy | None = None):
        self.data = dataset
        self.policy = policy or Policy.load()
        self.sentences = boundaries(dataset)
        self.tokenizer = tokenizer
        self.model = encoder("nli")
        self.words = {k: [terms(s.text) for s in ss] for k, ss in self.sentences.items()}

    def _citation(self, claim: str, s: Sentence, stance: str, prob: float) -> Citation:
        doc = self.data.resolve(s.span_id)
        digest = sha256(s.text.encode())
        cid = fingerprint(
            [
                self.data.manifest_id,
                self.policy.identity,
                claim,
                s.span_id,
                s.start,
                s.end,
                digest,
                stance,
                prob,
            ]
        )
        return Citation(
            cid,
            s.span_id,
            doc.document_id,
            s.number,
            s.start,
            s.end,
            s.text,
            digest,
            str(doc.record(self.data.source)["source_uri"]),
            stance,
            prob,
        )

    def validate(self, result: Finding) -> None:
        if result.verdict != status(result.citations):
            raise ValidationError("Unresolved verdict.")
        seen = set()
        for c in result.citations:
            self.data.resolve(c.span_id)
            options = self.sentences[c.span_id]
            if (
                not 0 <= c.sentence < len(options)
                or c.stance not in ("support", "contradiction")
                or not self.policy.min_probability <= c.confidence <= 1
                or c.citation_id in seen
                or self._citation(result.claim, options[c.sentence], c.stance, c.confidence) != c
            ):
                raise ValidationError("Unresolved citation mapping.")
            seen.add(c.citation_id)

    def select(self, claim: str, hits: list[Hit]) -> list[Sentence]:
        wanted = terms(claim)
        selected = []
        for hit in hits[: self.policy.documents]:
            doc = self.data.resolve(hit.span_id)
            if hit.document_id != doc.document_id:
                raise ValidationError("Invalid evidence scope.")
            candidates = []
            for s, wordset in zip(
                self.sentences[hit.span_id], self.words[hit.span_id], strict=True
            ):
                shared = len(wordset & wanted)
                if (
                    shared >= min(2, len(wanted))
                    and wanted
                    and shared / len(wanted) >= self.policy.min_overlap
                    and not INSTRUCTION.search(s.text)
                ):
                    candidates.append((shared / (len(wordset) + len(wanted)), s))
            candidates.sort(key=lambda x: -x[0])
            selected.extend(s for _, s in candidates[: self.policy.sentences_per_doc])
        return selected

    @torch.inference_mode()
    def classify(self, claim: str, sentences: list[Sentence]) -> list[list[float]]:
        if not sentences:
            return []
        inputs = self.tokenizer(
            [s.text for s in sentences],
            [claim] * len(sentences),
            padding=True,
            return_tensors="pt",
            truncation=False,
        )
        if inputs.input_ids.shape[1] > self.policy.max_tokens:
            raise ValidationError("Pair exceeded verifier budget.")
        return self.model(**inputs).logits.softmax(dim=1).tolist()

    def verify(self, claim: str, hits: list[Hit]) -> Finding:
        query_tokens(claim)
        candidates = self.select(claim, hits)
        # Skip overlong pairs rather than reporting a full quote for a truncated premise.
        lengths = self.tokenizer(
            [claim, *[s.text for s in candidates]], add_special_tokens=False, verbose=False
        ).input_ids
        admitted = [
            s
            for s, w in zip(candidates, lengths[1:], strict=True)
            if len(w) + len(lengths[0]) + 3 <= self.policy.max_tokens
        ]
        scores = self.classify(claim, admitted)
        pool = []
        for sentence, probs in zip(admitted, scores, strict=True):
            label = LABELS[probs.index(max(probs))]
            if label != "insufficient" and max(probs) >= self.policy.min_probability:
                pool.append(self._citation(claim, sentence, label, max(probs)))
        chosen = []
        counts = Counter()
        for c in sorted(pool, key=lambda x: -x.confidence):
            if counts[c.stance] < self.policy.max_citations_per_side:
                chosen.append(c)
                counts[c.stance] += 1
        citations = tuple(chosen)
        verdict = status(citations)
        reason = {
            "support": "entailing_sentence",
            "contradiction": "contradicting_sentence",
            "conflict": "both_stances",
            "insufficient": "below_threshold" if admitted else "no_admissible_sentence",
        }[verdict]
        confidence = chosen[0].confidence if len(counts) == 1 else None
        result = Finding(claim, verdict, confidence, citations, len(scores), reason)
        self.validate(result)
        return result
