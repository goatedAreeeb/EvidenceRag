"""Replay saved development decisions against SciFact. Never run inference or fit a model."""

import json
import tarfile
from collections import Counter
from pathlib import Path

from evidencerag.assets import ASSETS, asset
from evidencerag.core import ValidationError, fingerprint, unique_fields
from evidencerag.ingest.manifest import load_dataset

from .assessment import Gold, annotation, assess, paired, summarize
from .v2_split import partitions, summary

AUDIT = Path("experiments/v2-audit.json")
ROWS = Path("artifacts/v2-audit/rows.json")
RESULT = Path("experiments/decision-audit.json")
SIDES = {"support", "contradiction"}


def require(valid: bool) -> None:
    if not valid:
        raise ValidationError("Saved decisions disagree with the frozen internal audit.")


def classify(row: dict, gold: Gold, lengths: dict[str, int]) -> str:
    """Recompute the annotation match, including every member of a rationale."""
    links = set()
    for doc, i, side in row["links"]:
        require(type(i) is int and 0 <= i < lengths.get(doc, 0) and side in SIDES)
        links.add((doc, i, side))
    sides = {side for _, _, side in links}
    label = "conflict" if len(sides) > 1 else next(iter(sides), "insufficient")
    expected = assess(row["id"], gold, label, links)
    # JSON represents links as arrays. Check order and uniqueness as well as totals.
    require(fingerprint({k: row[k] for k in expected}) == fingerprint(expected))
    if label == "conflict":
        return "conflict_complete" if expected["complete"] else "conflict_incomplete"
    if label == "insufficient":
        return "abstained"
    if not expected["correct"]:
        return "wrong"
    return "joint" if expected["complete"] else "label_only"


def compare(
    rows: dict[str, list[dict]],
    audit: dict,
    gold: dict[str, Gold],
    lengths: dict[str, int],
    groups: list[list[str]],
) -> dict:
    ids = sorted(gold)
    require(set(rows) == {"v1", "v2"})
    require(fingerprint(ids) == audit["partitions"]["audit"]["ids_sha256"])
    outcomes = {}
    for name, records in rows.items():
        require(sorted(r["id"] for r in records) == ids)
        outcomes[name] = {r["id"]: classify(r, gold[r["id"]], lengths) for r in records}
        require(summarize(records) == audit["scores"][name])
    pairs = {key: (outcomes["v1"][key], outcomes["v2"][key]) for key in ids}
    changes = {k: int(b == "joint") - int(a == "joint") for k, (a, b) in pairs.items()}
    return {
        "audit_sha256": fingerprint(audit),
        "annotations_sha256": ASSETS["annotations"]["sha256"],
        "saved_rows_sha256": fingerprint(rows),
        "paired_joint_per_claim": paired(groups, changes, audit["seed"], audit["draws"]),
        "requires_multiple_sentences": sum(
            bool(g.alternatives) and all(len(group) > 1 for group in g.alternatives)
            for g in gold.values()
        ),
        "transitions": [
            {"v1": a, "v2": b, "count": n} for (a, b), n in sorted(Counter(pairs.values()).items())
        ],
    }


def replay() -> dict:
    audit = json.loads(AUDIT.read_bytes(), object_pairs_hook=unique_fields)
    data = load_dataset("scifact")
    parts = partitions(data)
    require(audit["dataset"] == data.manifest_id and audit["partitions"] == summary(parts))
    groups = parts["audit"]
    ids = {key for group in groups for key in group}
    questions = {q.query_id: q.text for q in data.development if q.query_id in ids}
    gold = {}
    with tarfile.open(asset("annotations"), "r:gz") as archive:
        corpus = archive.extractfile("data/corpus.jsonl")
        claims = archive.extractfile("data/claims_train.jsonl")
        if corpus is None or claims is None:
            raise ValidationError("Incomplete annotation archive.")
        lengths = {str(x["doc_id"]): len(x["abstract"]) for x in map(json.loads, corpus)}
        for item in map(json.loads, claims):
            key = str(item["id"])
            if key in questions:
                require(key not in gold and item["claim"].split() == questions[key].split())
                gold[key] = annotation(item["evidence"], lengths)
    rows = json.loads(ROWS.read_bytes(), object_pairs_hook=unique_fields)
    return compare(rows, audit, gold, lengths, groups)


if __name__ == "__main__":
    result = replay()
    if RESULT.exists():
        require(result == json.loads(RESULT.read_bytes(), object_pairs_hook=unique_fields))
    print(json.dumps(result, indent=2, allow_nan=False, sort_keys=True))
