"""Read the reviewed snapshot only. Nothing is extracted to an archive-controlled path."""

import io
import json
import os
import tempfile
import time
import urllib.request
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, fields
from http.client import HTTPException
from pathlib import Path
from types import MappingProxyType

from ..core import ValidationError, read_limited, sha256, unique_fields

URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip"
ARCHIVE = Path("data/raw/scifact.zip")
MAX_ARCHIVE = 8 * 1024 * 1024
LIMITS = {
    "corpus.jsonl": 12 * 1024 * 1024,
    "queries.jsonl": 1024 * 1024,
    "qrels/train.tsv": 128 * 1024,
    "qrels/test.tsv": 128 * 1024,
}


@dataclass(frozen=True, slots=True)
class Source:
    name: str
    source: str
    retrieved: str
    license: str
    files: Mapping[str, str]
    archive_sha256: str | None = None
    beir_md5: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.files, Mapping) or self.files.keys() != LIMITS.keys():
            raise ValidationError("Invalid source file list.")
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))

    def metadata(self) -> dict[str, object]:
        result = {field.name: getattr(self, field.name) for field in fields(self)}
        return {**result, "files": dict(self.files)}

    @classmethod
    def load(cls, name: str) -> "Source":
        if name not in ("fixture", "scifact"):
            raise ValidationError("Unknown corpus.")
        path = Path("data/manifests") / f"{name}.json"
        try:
            spec = cls(**json.loads(read_limited(path, 8192), object_pairs_hook=unique_fields))
        except (ValueError, TypeError) as exc:
            raise ValidationError("Invalid source manifest.") from exc
        if (
            spec.name != name
            or not all(isinstance(v, str) and v.strip() for v in (spec.license, spec.retrieved))
            or spec.source != (URL if name == "scifact" else "repo:tests/fixtures/mini")
        ):
            raise ValidationError("Invalid source metadata.")
        return spec


def _members(data: bytes, spec: Source) -> dict[str, bytes]:
    if sha256(data) != spec.archive_sha256:
        raise ValidationError("Wrong SciFact archive SHA-256. Check the pinned release.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            payload = {}
            for name, limit in LIMITS.items():
                member = archive.getinfo(f"scifact/{name}")
                if member.file_size > limit:
                    raise ValidationError("Archive member exceeds input budget.")
                payload[name] = archive.read(member)
            return payload
    except (zipfile.BadZipFile, KeyError, RuntimeError) as exc:
        raise ValidationError("Invalid SciFact ZIP contents.") from exc


def _verify(payload: dict[str, bytes], spec: Source) -> None:
    if {name: sha256(body) for name, body in payload.items()} != spec.files:
        raise ValidationError("Snapshot mismatch. Restore the pinned inputs.")


def read_source(spec: Source) -> dict[str, bytes]:
    if spec.name == "fixture":
        payload = {
            name: read_limited(Path("tests/fixtures/mini") / name, limit)
            for name, limit in LIMITS.items()
        }
    elif spec.name == "scifact":
        if not ARCHIVE.is_file():
            raise ValidationError("SciFact is missing. Run 'evidencerag fetch' first.")
        payload = _members(read_limited(ARCHIVE, MAX_ARCHIVE), spec)
    else:
        raise ValidationError("Unknown corpus.")
    _verify(payload, spec)
    return payload


def fetch() -> Source:
    """Explicit, bounded HTTPS download. Never replace an existing file."""
    spec = Source.load("scifact")
    if not ARCHIVE.resolve().is_relative_to(Path.cwd()):
        raise ValidationError("Data destination must stay within the project.")
    if ARCHIVE.exists():
        read_source(spec)
        return spec

    # Do not follow redirects to unreviewed destinations.
    client = urllib.request.build_opener(_NoRedirect())
    deadline = time.monotonic() + 90
    data = bytearray()
    try:
        with client.open(URL, timeout=15) as response:
            while block := response.read1(64 * 1024):
                data.extend(block)
                if len(data) > MAX_ARCHIVE or time.monotonic() > deadline:
                    raise ValidationError("Download exceeded the time or size limit.")
    except (OSError, HTTPException) as exc:
        raise ValidationError(
            "SciFact download failed. Check connectivity or use a local ZIP."
        ) from exc
    _verify(_members(bytes(data), spec), spec)
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ARCHIVE.parent) as folder:
        staged = Path(folder) / "scifact.zip"
        staged.write_bytes(data)
        # Windows rename fails on collision. POSIX rename would replace an existing file.
        if os.name == "nt":
            staged.rename(ARCHIVE)
        else:
            ARCHIVE.hardlink_to(staged)
    return spec


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None
