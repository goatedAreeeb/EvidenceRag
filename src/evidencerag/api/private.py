"""Direct IAM-authenticated Lambda invocation. No public URL or HTTP session state."""

import logging
from functools import lru_cache

from ..core import ValidationError, encode, fingerprint
from ..ingest.manifest import load_dataset
from ..retrieval.engine import Engine
from ..routing.planner import answer, plan
from ..verify.claims import Verifier
from ..verify.learned import LearnedVerifier
from .routes import Check

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def services() -> tuple[Engine, dict[str, Verifier]]:
    data = load_dataset("scifact")
    engine = Engine(data)
    base = Verifier(data, engine.dense.tokenizer)
    return engine, {"v1": base, "v2": LearnedVerifier(base, engine.dense)}


def handler(event: object, context: object) -> dict:
    try:
        if type(event) is not dict or len(encode(event)) > 16384:
            raise ValidationError("Request limit exceeded.")
        body = None
        if event != {"operation": "ready"}:
            body = Check.model_validate(event)
            if body.corpus_id != "scifact" or (body.verifier == "v2" and body.strategy != "hybrid"):
                raise ValidationError("Unsupported corpus or policy.")
            plan(body.query, body.evidence_budget)
    except (ValueError, TypeError, RecursionError):
        return {"status": "error", "code": "INVALID_REQUEST"}
    try:
        engine, versions = services()
        if body is None:
            return {
                "status": "ready",
                "documents": len(engine.dataset.passages),
                "manifest": engine.dataset.manifest_id,
                "verifiers": {name: v.policy.identity for name, v in versions.items()},
            }
        report = answer(
            engine, versions[body.verifier], body.query, body.evidence_budget, body.strategy
        )
        if (
            fingerprint({k: v for k, v in report.items() if k != "report_id"})
            != report["report_id"]
        ):
            raise RuntimeError("Integrity failure")
        return {"status": "ok", "report": report}
    except Exception:
        logger.error("Private inference unavailable")
        raise RuntimeError("Inference unavailable") from None
