"""Plan first, then use bounded title terms as data for an explicit second hop."""

import re
from dataclasses import asdict, dataclass

from ..core import MAX_QUERY, ValidationError, query_tokens, tokens
from ..generate.dossier import extract, synthesize
from ..retrieval.engine import Engine
from ..verify.claims import INSTRUCTION, Finding, Verifier, terms

FOLLOW = re.compile(r"\s+(?:and\s+)?then\s+|(?:;\s*then\s+)|\s*->\s*", re.I)
COMPARE = re.compile(r"\s+(?:versus|vs\.?|compared (?:with|to))\s+", re.I)
QUESTION = re.compile(r"^(?:what|why|which|when|how|where|who|can|does|is|did|are)\b", re.I)


@dataclass(frozen=True)
class Plan:
    route: str
    reason: str
    claims: tuple[str, ...]
    budgets: tuple[int, ...]


def plan(query: str, budget: int = 20) -> Plan:
    query_tokens(query)
    if type(budget) is not int or not 4 <= budget <= 20:
        raise ValidationError("Evidence budget must be between 4 and 20.")
    query = query.strip()
    if FOLLOW.search(query):
        clauses = tuple(s.strip(" ;,") for s in FOLLOW.split(query))
        if len(clauses) != 2:
            raise ValidationError("A multi-hop request permits exactly two hops.")
        route, reason = "multi_hop", "explicit follow-up"
    elif COMPARE.search(query) or query.casefold().startswith("compare "):
        body = re.sub(r"^compare\s+", "", query, flags=re.I)
        clauses = (
            tuple(COMPARE.split(body))
            if COMPARE.search(body)
            else tuple(re.split(r"\s+(?:and|with)\s+", body, maxsplit=1, flags=re.I))
        )
        if len(clauses) != 2:
            raise ValidationError("Separate two comparisons with 'versus'.")
        route, reason = "comparison", "two comparison targets"
    else:
        clauses = extract(query)
        if len(clauses) > 1:
            route, reason = "comparison", "independent clauses"
        elif is_lookup(query):
            route, reason = "lookup", "question or short search phrase"
        else:
            route, reason = "claim", "single declarative statement"
    for value in clauses:
        query_tokens(value)
    share, extra = divmod(budget, len(clauses))
    return Plan(route, reason, clauses, tuple(share + (i < extra) for i in range(len(clauses))))


def is_lookup(claim: str) -> bool:
    return bool(QUESTION.search(claim) or claim.endswith("?") or len(tokens(claim)) < 3)


def answer(
    engine: Engine, verifier: Verifier, query: str, budget: int = 20, strategy: str = "hybrid"
) -> dict:
    if engine.dataset.manifest_id != verifier.data.manifest_id:
        raise ValidationError("Mixed corpus interfaces.")
    route = plan(query, budget)
    steps = []
    findings = []
    bridge = []
    for number, (claim, k) in enumerate(zip(route.claims, route.budgets, strict=True)):
        search = claim
        if number and route.route == "multi_hop" and bridge:
            for term in bridge:
                if len(search) + len(term) + 1 > MAX_QUERY:
                    break
                search += f" {term}"
            query_tokens(search)
        ranks, _ = engine.stages(search, k, strategy)
        hits = ranks[strategy]
        if not number and route.route == "multi_hop" and hits:
            first = engine.dataset.resolve(hits[0].span_id)
            if not INSTRUCTION.search(first.title) and terms(first.text) & terms(claim):
                bridge = [
                    t for t in tokens(first.title) if t in terms(first.title) and 2 < len(t) <= 32
                ][:3]
        candidates = []
        for hit in hits:
            passage = engine.dataset.resolve(hit.span_id)
            if passage.document_id != hit.document_id:
                raise ValidationError("Candidate provenance failure.")
            candidates.append({**asdict(hit), "title": passage.title})
        if is_lookup(claim) or INSTRUCTION.search(claim):
            finding = Finding(claim, "insufficient", None, (), 0, "retrieval_only")
        else:
            finding = verifier.verify(claim, hits)
        findings.append(finding)
        steps.append(
            {
                "search": search,
                "budget": k,
                "hits": candidates,
                "bridge_source": steps[0]["hits"][0]["span_id"] if search != claim else None,
            }
        )
    trace = {
        **asdict(route),
        "strategy": strategy,
        "steps": steps,
        "budget": budget,
        "candidates": sum(len(s["hits"]) for s in steps),
        "tokens": sum(len(tokens(s["search"])) for s in steps),
    }
    return synthesize(verifier, query, findings, trace, engine.settings.identity)
