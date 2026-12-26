"""Parse BEIR into one title + abstract passage per document and a sealed split."""

import json
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from types import MappingProxyType

from ..core import (
    TOKENIZER,
    ValidationError,
    fingerprint,
    query_tokens,
    sha256,
    tokens,
    unique_fields,
)
from .sources import Source, read_source

PARSER = "beir-title-lf-abstract-v1"
SPLIT_POLICY = "train-minus-test-token-multiset-dice-ge-0.90-v1"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
MAX_ROWS = 10_000


@dataclass(frozen=True, slots=True)
class Passage:
    document_id: str
    title: str
    abstract: str
    span_id: str
    content_hash: str

    @classmethod
    def create(cls, scope: str, doc_id: str, title: str, abstract: str) -> "Passage":
        content_hash = sha256(f"{title}\n{abstract}".encode())
        span_id = fingerprint([scope, doc_id, content_hash])
        return cls(doc_id, title, abstract, span_id, content_hash)

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.abstract}"

    def record(self, source: Source) -> dict[str, object]:
        """Unicode code point offsets, end-exclusive in the unmodified composite."""
        boundary = len(self.title)
        return {
            "document_id": self.document_id,
            "source_uri": f"{source.source}#corpus.jsonl/{self.document_id}",
            "source_version": source.files["corpus.jsonl"],
            "span_id": self.span_id,
            "start": 0,
            "end": len(self.text),
            "sha256": self.content_hash,
            "sections": [
                {"id": f"{self.span_id}:title", "start": 0, "end": boundary},
                {"id": f"{self.span_id}:abstract", "start": boundary + 1, "end": len(self.text)},
            ],
        }


@dataclass(frozen=True, slots=True)
class Question:
    query_id: str
    text: str
    relevant: frozenset[str]


@dataclass(frozen=True, slots=True)
class Split:
    train_count: int
    train_judgments: int
    test_count: int
    test_judgments: int
    held_out_ids_sha256: str
    excluded_train_ids: tuple[str, ...]
    exact_overlaps: int
    development_ids: tuple[str, ...]
    development_judgments: int
    name: str = "development"
    policy: str = SPLIT_POLICY


@dataclass(frozen=True, slots=True)
class Dataset:
    source: Source
    passages: Mapping[str, Passage]
    development: tuple[Question, ...]
    split: Split
    manifest_id: str

    def resolve(self, span_id: str) -> Passage:
        if not isinstance(span_id, str) or span_id not in self.passages:
            raise ValidationError("Unknown span in this corpus.")
        return self.passages[span_id]

    def manifest(self) -> dict[str, object]:
        return {
            "dataset_manifest_id": self.manifest_id,
            "input": self.source.metadata(),
            "parser": PARSER,
            "tokenizer": TOKENIZER,
            "documents": len(self.passages),
            "split": asdict(self.split),
        }


def _records(data: bytes, *, corpus: bool) -> Iterator[tuple[str, str, str]]:
    rows = data.splitlines()
    if not 1 <= len(rows) <= MAX_ROWS:
        raise ValidationError("Unexpected JSONL row count.")
    seen: set[str] = set()
    for line_no, raw in enumerate(rows, 1):
        error = f"Invalid {'document' if corpus else 'query'} at row {line_no}."
        if len(raw) > 64 * 1024:
            raise ValidationError(error)
        try:
            row = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or not isinstance(row.get("metadata", {}), dict):
                raise ValidationError(error)
            key, text = row["_id"], row["text"]
            title = row["title"] if corpus else ""
            if (
                not isinstance(key, str)
                or not ID.fullmatch(key)
                or key in seen
                or not isinstance(title, str)
                or (corpus and not title.strip())
                or not isinstance(text, str)
                or not text.strip()
                or "\0" in title + text
                or len((title + text).encode()) > 48 * 1024
            ):
                raise ValidationError(error)
            if not corpus:
                query_tokens(text)
        except (KeyError, ValueError, RecursionError) as exc:
            raise ValidationError(error) from exc
        seen.add(key)
        yield key, title, text


def _judgments(data: bytes, queries: set[str], docs: set[str]) -> dict[str, set[str]]:
    rows = data.splitlines()
    if not 2 <= len(rows) <= MAX_ROWS or rows[0] != b"query-id\tcorpus-id\tscore":
        raise ValidationError("Expected BEIR qrels header and positive judgments.")
    result: dict[str, set[str]] = {}
    for line_no, raw in enumerate(rows[1:], 2):
        try:
            qid, doc_id, relevance = raw.decode("ascii").split("\t")
            if (
                qid not in queries
                or doc_id not in docs
                or relevance != "1"
                or doc_id in result.setdefault(qid, set())
            ):
                raise ValueError
        except ValueError as exc:
            raise ValidationError(
                f"Invalid or duplicate binary judgment at row {line_no}."
            ) from exc
        result[qid].add(doc_id)
    return result


def _partition(
    texts: dict[str, str], train: dict[str, set[str]], test: dict[str, set[str]]
) -> tuple[tuple[Question, ...], Split]:
    if train.keys() & test.keys() or train.keys() | test.keys() != texts.keys():
        raise ValidationError("Overlapping split IDs or unassigned queries.")
    # Do not expose held-out text or labels to the index or evaluator.
    held = [Counter(tokens(texts[qid])) for qid in sorted(test)]
    exact = {tuple(tokens(texts[qid])) for qid in test}
    excluded: list[str] = []
    questions: list[Question] = []
    exact_count = 0
    for qid in sorted(train):
        terms = tokens(texts[qid])
        bag = Counter(terms)
        exact_count += tuple(terms) in exact
        # Multiset Sorensen-Dice >= 0.90, using integers at the boundary.
        if any(20 * (bag & other).total() >= 9 * (len(terms) + other.total()) for other in held):
            excluded.append(qid)
        else:
            questions.append(Question(qid, texts[qid], frozenset(train[qid])))
    if not questions:
        raise ValidationError("No development queries remain after overlap removal.")
    split = Split(
        train_count=len(train),
        train_judgments=sum(map(len, train.values())),
        test_count=len(test),
        test_judgments=sum(map(len, test.values())),
        held_out_ids_sha256=fingerprint(sorted(test)),
        excluded_train_ids=tuple(excluded),
        exact_overlaps=exact_count,
        development_ids=tuple(q.query_id for q in questions),
        development_judgments=sum(len(q.relevant) for q in questions),
    )
    return tuple(questions), split


def load_dataset(name: str) -> Dataset:
    source = Source.load(name)
    data = read_source(source)
    scope = fingerprint([source.name, source.files["corpus.jsonl"], PARSER])
    passages: dict[str, Passage] = {}
    for doc_id, title, abstract in _records(data["corpus.jsonl"], corpus=True):
        passage = Passage.create(scope, doc_id, title, abstract)
        passages[passage.span_id] = passage
    doc_ids = {p.document_id for p in passages.values()}
    texts = {key: text for key, _, text in _records(data["queries.jsonl"], corpus=False)}
    train = _judgments(data["qrels/train.tsv"], set(texts), doc_ids)
    test = _judgments(data["qrels/test.tsv"], set(texts), doc_ids)
    development, split = _partition(texts, train, test)
    identity = fingerprint([source.metadata(), PARSER, TOKENIZER, asdict(split)])
    return Dataset(source, MappingProxyType(passages), development, split, identity)
