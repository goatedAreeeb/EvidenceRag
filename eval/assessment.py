"""Pure, auditable claim metrics and paired document-cluster bootstrap."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from random import Random
from statistics import mean

from evidencerag.core import ValidationError, tokens
from evidencerag.ingest.manifest import Question
from evidencerag.metrics import latency_ms

LABELS = ("support", "contradiction", "insufficient")
Link = tuple[str, int, str]


@dataclass(frozen=True)
class Gold:
    label: str
    alternatives: tuple[frozenset[Link], ...]

    @property
    def links(self) -> frozenset[Link]:
        return frozenset().union(*self.alternatives)


def annotation(evidence: dict, lengths: dict[str, int]) -> Gold:
    rationales = []
    sides = set()
    for doc, sets in evidence.items():
        for group in sets:
            side = {"SUPPORT": "support", "CONTRADICT": "contradiction"}[group["label"]]
            members = group["sentences"]
            if not members or any(type(i) is not int or not 0 <= i < lengths[doc] for i in members):
                raise ValidationError("Rationale outside sentence boundaries")
            rationales.append(frozenset((doc, i, side) for i in members))
            sides.add(side)
    verdict = "conflict" if len(sides) > 1 else next(iter(sides), "insufficient")
    return Gold(verdict, tuple(rationales))


def aggregate(labels: list[str]) -> str:
    """Require all clauses to agree for a directional answer to a compound input."""
    if not labels or "insufficient" in labels:
        return "insufficient"
    return labels[0] if len(set(labels)) == 1 else "conflict"


def assess(qid: str, gold: Gold, predicted: str, cited: set[Link]) -> dict:
    return {
        "id": qid,
        "gold": gold.label,
        "prediction": predicted,
        "correct": int(gold.label == predicted),
        "matches": len(cited & gold.links),
        "cited": len(cited),
        "expected": len(gold.links),
        "complete": int(any(group <= cited for group in gold.alternatives)),
        "links": sorted(cited),
    }


def ratio(a: int, b: int) -> float | None:
    return a / b if b else None


def summarize(rows: list[dict]) -> dict:
    counts = Counter((x["gold"], x["prediction"]) for x in rows)
    labels = [*LABELS, "conflict"]
    by_class = {}
    for label in labels:
        right = counts[label, label]
        true = sum(counts[label, k] for k in labels)
        emitted = sum(counts[k, label] for k in labels)
        by_class[label] = {
            "n": true,
            "predicted": emitted,
            "precision": ratio(right, emitted),
            "recall": ratio(right, true),
            "f1": ratio(2 * right, emitted + true),
        }
    accepted = [x for x in rows if x["prediction"] in LABELS[:2]]
    totals = {
        k: sum(x[k] for x in rows) for k in ("correct", "matches", "cited", "expected", "complete")
    }
    error_ids = defaultdict(list)
    for x in rows:
        if not x["correct"]:
            key = x["gold"] + "->" + x["prediction"]
            if len(error_ids[key]) < 3:
                error_ids[key].append(x["id"])
    return {
        "n": len(rows),
        "totals": totals,
        "accuracy": totals["correct"] / len(rows),
        "directional_coverage": len(accepted) / len(rows),
        "selective_error": ratio(sum(1 - x["correct"] for x in accepted), len(accepted)),
        "abstention_precision": by_class["insufficient"]["precision"],
        "citation_precision": ratio(totals["matches"], totals["cited"]),
        "evidence_recall": ratio(totals["matches"], totals["expected"]),
        "any_complete_rationale": ratio(totals["complete"], sum(x["expected"] > 0 for x in rows)),
        "classes": by_class,
        "confusion": {k: {v: counts[k, v] for v in labels} for k in labels},
        "failures": dict(error_ids),
        "ms": latency_ms([x["ms"] for x in rows]),
        "mean_query_tokens": mean(x["query_tokens"] for x in rows),
        "mean_pairs": mean(x["checked"] for x in rows),
    }


def clusters(questions: tuple[Question, ...]) -> list[list[str]]:
    """Connected components sharing a qrel document or >=0.90 token multiset Dice."""
    ids = [q.query_id for q in questions]
    bags = [Counter(tokens(q.text)) for q in questions]
    parents = list(range(len(ids)))

    def find(i: int) -> int:
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, q in enumerate(questions):
        for j in range(i):
            if q.relevant & questions[j].relevant or (
                20 * (bags[i] & bags[j]).total() >= 9 * (bags[i].total() + bags[j].total())
            ):
                parents[find(i)] = find(j)
    groups = defaultdict(list)
    for i, key in enumerate(ids):
        groups[find(i)].append(key)
    return list(groups.values())


def paired(groups: list[list[str]], changes: dict[str, float], seed: int, draws: int) -> dict:
    if sorted(changes) != sorted(qid for group in groups for qid in group):
        raise ValidationError("Mismatched resampling units")
    rng = Random(seed)
    units = [(sum(changes[key] for key in group), len(group)) for group in groups]
    samples = []
    for _ in range(draws):
        values = rng.choices(units, k=len(units))
        samples.append(sum(v for v, _ in values) / sum(n for _, n in values))
    samples.sort()
    return {
        "delta": mean(changes.values()),
        "p025": samples[draws // 40],
        "p975": samples[-1 - draws // 40],
        "groups": len(groups),
    }
