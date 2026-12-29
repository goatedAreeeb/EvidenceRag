"""Serve only reviewed aggregate measurements, independent of model dependencies."""

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..core import fingerprint, read_limited, unique_fields

# Canonical JSON hashes survive Windows line endings. New studies need explicit review.
SNAPSHOTS = {
    "retrieval-development": "48881a55e2d674ce139a8c50c156e865df6a2a6264ca4cf412f9a3628ed2d31f",
    "retrieval-held-out": "a1adb3fd9b4be27cbda3e920af0b470bf326bf169c956135d641caff6e6f5203",
    "verification-held-out": "f7fc728cfac6f0098502e163b9f818514ba4f3efe0e71dfdfd02f5b036e2dd9f",
    "v2-audit": "44b446a3ce59e3722a3072026c30b3c223a9b5c5437f27b4d1c5aa1dc5d84221",
    "decision-audit": "9f6191a4750045a5e86bcfa2146ed86c958d3abdea002d3e16ffa77d7dd914e8",
}


@dataclass(frozen=True)
class Identity:
    dataset: str
    retrieval: str
    index: str
    v1: str
    v2: str


def _read(root: Path, name: str) -> dict | None:
    try:
        raw = read_limited(root / f"{name}.json", 65536)
        data = json.loads(raw, object_pairs_hook=unique_fields)
        if fingerprint(data) == SNAPSHOTS[name]:
            return data
    except (OSError, ValueError, RecursionError):
        pass
    return None


def _decisions(audit: dict, decisions: dict) -> dict:
    result = {}
    for version, score in audit["scores"].items():
        counts = Counter()
        for pair in decisions["transitions"]:
            counts[pair[version]] += pair["count"]
        answered = counts["joint"] + counts["label_only"] + counts["wrong"]
        result[version] = {
            **{k: score[k] for k in ("n", "accuracy", "citation_precision", "ms")},
            "any_complete_rationale": score["any_complete_rationale"],
            "answered": answered,
            "joint": counts["joint"],
            "label_only": counts["label_only"],
            "wrong": counts["wrong"],
            "abstained": counts["abstained"],
            "conflicts": counts["conflict_complete"] + counts["conflict_incomplete"],
            "complete_in_conflicts": counts["conflict_complete"],
            "complete": score["totals"]["complete"],
        }
    return result


def benchmarks(active: Identity | None = None, root: Path = Path("experiments")) -> dict:
    """The offline preview has no active model. The API always binds a live identity."""
    runs = []
    output = {"runs": runs}
    for split in ("development", "held-out"):
        record = _read(root, f"retrieval-{split}")
        if not record:
            continue
        if active and (
            record["dataset_manifest_id"] != active.dataset
            or record["config_id"] != active.retrieval
        ):
            continue
        runs.append({k: record[k] for k in ("split", "sample_count", "results", "config_id")})
        if split == "held-out":
            study = _read(root, "verification-held-out")
            if (
                study
                and study["experiment_id"] == record["experiment_id"]
                and (not active or study["verification_id"] == active.v1)
            ):
                output["held_out"] = study["variants"]["hybrid"]["confusion"]

    audit = _read(root, "v2-audit")
    decisions = _read(root, "decision-audit")
    if not runs or not audit or not decisions or decisions["audit_sha256"] != fingerprint(audit):
        return output
    if active and (
        audit["dataset"] != active.dataset
        or audit["index"] != active.index
        or audit["policies"] != {"v1": active.v1, "v2": active.v2}
    ):
        return output
    output["audit"] = _decisions(audit, decisions)
    output["accuracy_interval"] = audit["paired"]["correct"]
    output["always_abstain_correct"] = audit["scores"]["v1"]["classes"]["insufficient"]["n"]
    return output
