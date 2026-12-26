"""Shared contracts for the local CLI and evaluation code."""

import hashlib
import json
import re
from collections.abc import Iterable
from pathlib import Path

MAX_QUERY = 2048
MAX_K = 50
TOKENIZER = "unicode-casefold-alnum-v1"


class ValidationError(ValueError):
    """Safe, bounded diagnostics. Never include text from a document or query."""


def tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


def query_tokens(text: str) -> list[str]:
    if not isinstance(text, str) or len(text) > MAX_QUERY or "\0" in text:
        raise ValidationError("Expected a query of at most 2048 characters.")
    terms = tokens(text)
    if not terms:
        raise ValidationError("Query requires at least one letter or number.")
    return terms


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: object) -> bytes:
    return (
        json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()


def fingerprint(value: object) -> str:
    return sha256(encode(value))


def unique_fields(items: Iterable[tuple[str, object]]) -> dict[str, object]:
    output: dict[str, object] = {}
    for key, value in items:
        if key in output:
            raise ValidationError("Duplicate JSON field.")
        output[key] = value
    return output


def read_limited(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValidationError("File exceeds input budget.")
    return data
