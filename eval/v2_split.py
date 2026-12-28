"""Development only. Never load test claims or labels for V2 model selection."""

from random import Random

from evidencerag.core import ValidationError, fingerprint
from evidencerag.ingest.manifest import Dataset

from .assessment import clusters

SEED = 20261228


def partitions(data: Dataset) -> dict[str, list[list[str]]]:
    groups = clusters(data.development)
    Random(SEED).shuffle(groups)
    a, b = len(groups) * 65 // 100, len(groups) * 80 // 100
    result = {"fit": groups[:a], "calibration": groups[a:b], "audit": groups[b:]}
    ids = [k for group in groups for k in group]
    if (
        not all(result.values())
        or len(ids) != len(set(ids))
        or set(ids) != set(data.split.development_ids)
        or set(ids).intersection(data.split.excluded_train_ids)
    ):
        raise ValidationError("Development groups overlap or have missing members.")
    return result


def summary(parts: dict[str, list[list[str]]]) -> dict:
    return {
        name: {
            "groups": len(groups),
            "n": sum(map(len, groups)),
            "ids_sha256": fingerprint(sorted(k for g in groups for k in g)),
        }
        for name, groups in parts.items()
    }
