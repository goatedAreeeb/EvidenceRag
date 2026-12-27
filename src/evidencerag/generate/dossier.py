"""Claim boundary rules and citation-checked, deterministic synthesis."""

import re
from dataclasses import asdict

from ..assets import ASSETS
from ..core import ValidationError, fingerprint, query_tokens
from ..verify.claims import Finding, Verifier

MAX_CLAIMS = 4


def extract(text: str) -> tuple[str, ...]:
    """Conservative sentence and independent-clause boundaries. Reject silent truncation."""
    query_tokens(text)
    # Do not split decimal points or abbreviations followed by a lowercase token.
    clauses = re.split(r"(?:[;\n]+|(?<=[.!?])\s+(?=[A-Z0-9])|\s+(?:whereas|but)\s+)", text)
    claims = []
    for clause in clauses:
        clause = clause.strip(" ,")
        if not clause:
            continue
        query_tokens(clause)
        if clause not in claims:
            claims.append(clause)
    if not 1 <= len(claims) <= MAX_CLAIMS:
        raise ValidationError("Submit one to four independent claims.")
    return tuple(claims)


def synthesize(
    verifier: Verifier, original: str, findings: list[Finding], trace: dict, retrieval_id: str
) -> dict:
    """Accept only internally derived findings and revalidate every immutable link."""
    if tuple(x.claim for x in findings) != tuple(trace["claims"]):
        raise ValidationError("Report claim mismatch.")
    cards = []
    for finding in findings:
        verifier.validate(finding)
        summary = {
            "support": "The selected evidence supports this claim.",
            "contradiction": "The selected evidence contradicts this claim.",
            "conflict": "Sources disagree. Inspect evidence on both sides.",
            "insufficient": "Insufficient evidence to reach a verdict.",
        }[finding.verdict]
        cards.append({**asdict(finding), "summary": summary})
    answered = sum(c["verdict"] != "insufficient" for c in cards)
    body = {
        "schema": "evidencerag.v1",
        "corpus": verifier.data.source.name,
        "dataset_manifest_id": verifier.data.manifest_id,
        "retrieval_id": retrieval_id,
        "verification_id": verifier.policy.identity,
        "models": {
            name: {field: ASSETS[name][field] for field in ("model", "revision", "sha256")}
            for name in ("dense", "cross", "nli")
        },
        "verification_policy": asdict(verifier.policy),
        "query": original,
        "trace": trace,
        "claims": cards,
        "status": "abstained"
        if not answered
        else "complete"
        if answered == len(cards)
        else "partial",
        "limitations": [
            "Model scores are uncalibrated. Check each original passage.",
            "This report covers only the selected corpus and retrieval budget.",
        ],
    }
    return {"report_id": fingerprint(body), **body}
