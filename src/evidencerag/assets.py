"""Explicit acquisition of the reviewed model and annotation snapshots."""

import hashlib
import json
import os
import tempfile
import time
import urllib.request
from pathlib import Path

from .core import ValidationError

ASSETS = json.loads(Path("data/manifests/research.json").read_bytes())
MODELS = Path("artifacts/models")
PATHS = {
    "dense": MODELS / "dense/model.safetensors",
    "cross": MODELS / "cross/model.safetensors",
    "nli": MODELS / "nli/model.safetensors",
    "vocab": MODELS / "vocab.txt",
    "annotations": Path("data/raw/scifact-labels.tar.gz"),
}


def check(path: Path, expected: str) -> None:
    if not path.is_file():
        raise ValidationError("Missing research assets. Run python -m evidencerag.assets.")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValidationError("Local asset does not match pinned SHA-256.")


def asset(name: str) -> Path:
    path = PATHS[name]
    check(path, ASSETS[name]["sha256"])
    return path


def acquire(name: str) -> None:
    path = PATHS[name]
    if not path.resolve().is_relative_to(Path.cwd()):
        raise ValidationError("Asset destination outside project.")
    if path.exists():
        asset(name)
        return
    spec = ASSETS[name]
    url = spec.get("url") or (
        f"https://huggingface.co/{spec['model']}/resolve/{spec['revision']}/model.safetensors"
    )
    if not url.startswith(
        ("https://huggingface.co/", "https://scifact.s3-us-west-2.amazonaws.com/")
    ):
        raise ValidationError("Unapproved source.")
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / "asset"
        stop = time.monotonic() + 300
        with urllib.request.urlopen(url, timeout=30) as src, staged.open("xb") as out:
            while chunk := src.read(1024 * 1024):
                if time.monotonic() > stop or out.tell() + len(chunk) > 128 * 1024**2:
                    raise ValidationError("Download budget exceeded.")
                out.write(chunk)
        check(staged, spec["sha256"])
        if os.name == "nt":
            staged.rename(path)
        else:
            path.hardlink_to(staged)


if __name__ == "__main__":
    for key in PATHS:
        try:
            acquire(key)
        except (OSError, ValidationError) as exc:
            raise SystemExit(f"Could not verify {key}. Check connectivity and snapshot.") from exc
        print(f"Verified {key}: {ASSETS[key]['sha256']}")
