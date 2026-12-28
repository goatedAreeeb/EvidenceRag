"""A single loaded corpus, bounded compute and session-scoped immutable reports."""

import asyncio
import json
import re
import secrets
from dataclasses import asdict
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from ..assets import ASSETS
from ..core import ValidationError, encode, fingerprint
from ..ingest.manifest import load_dataset
from ..retrieval.engine import Engine
from ..routing.planner import answer
from ..verify.claims import Verifier
from ..verify.learned import LearnedVerifier
from ..verify.review import MODELS, review
from .reports import Reports

WEB = Path("web/src")
SESSION = "evidence_session"
TIMEOUT_SECONDS = 30


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=1, max_length=2048)
    corpus_id: Literal["scifact", "fixture"]
    strategy: Literal["bm25", "dense", "hybrid", "reranked"] = "hybrid"


class Search(Query):
    top_k: int = Field(default=10, ge=1, le=20)


class Check(Query):
    evidence_budget: int = Field(default=20, ge=4, le=20)
    verifier: Literal["v1", "v2"] = "v1"


def error(request: Request, status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "request_id": request.state.request_id,
                "retryable": status in (429, 503, 504),
            }
        },
        status_code=status,
    )


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    report_id: str = Field(pattern="^[0-9a-f]{64}$")
    citation_id: str = Field(pattern="^[0-9a-f]{64}$")


def create_app(name: str = "scifact", review_model: str | None = None) -> FastAPI:
    if review_model is not None and review_model not in MODELS:
        raise ValidationError("Unknown review model.")
    data = load_dataset(name)
    engine = Engine(data)
    verifier = Verifier(data, engine.dense.tokenizer)
    learned = LearnedVerifier(verifier, engine.dense) if name == "scifact" else None
    reports = Reports()
    compute = Lock()
    app = FastAPI(title="EvidenceRAG", version="2.0.0-rc1", docs_url=None, redoc_url=None)
    ready = {
        "corpus_id": name,
        "review_model": review_model,
        "documents": len(data.passages),
        "dataset_manifest_id": data.manifest_id,
        "retrieval_id": engine.settings.identity,
        "verification_id": verifier.policy.identity,
        "v2_verification_id": learned.policy.identity if learned else None,
        "models": {k: ASSETS[k]["model"] for k in ("dense", "cross", "nli")},
    }

    @app.middleware("http")
    async def restrict(req: Request, call_next):
        req.state.request_id = secrets.token_hex(8)
        host = req.headers.get("host", "")
        origin = req.headers.get("origin")
        if (
            not re.fullmatch(r"(127\.0\.0\.1|localhost)(:\d{1,5})?", host)
            or (origin and origin != f"http://{host}")
            or req.headers.get("sec-fetch-site") == "cross-site"
        ):
            return error(req, 403, "LOCAL_ONLY", "Only same-origin local requests are accepted.")
        if req.method == "POST":
            size = req.headers.get("content-length", "")
            if (
                not re.fullmatch(r"[0-9]{1,5}", size)
                or int(size) > 16384
                or "transfer-encoding" in req.headers
            ):
                return error(req, 413, "SIZE", "Use a JSON body up to 16 KiB.")
            if req.headers.get("content-type", "").split(";")[0] != "application/json":
                return error(req, 415, "MEDIA", "Expected application/json.")
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                response = await call_next(req)
        except TimeoutError:
            return error(req, 504, "TIMEOUT", "Local inference exceeded its time limit.")
        except Exception:
            return error(req, 500, "INTERNAL", "The local operation failed.")
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Request-ID": req.state.request_id,
                "Content-Security-Policy": (
                    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
                ),
            }
        )
        return response

    @app.exception_handler(HTTPException)
    async def protocol(req: Request, exc: HTTPException):
        return error(req, exc.status_code, "HTTP_ERROR", "Resource or method unavailable.")

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValidationError)
    async def invalid(req: Request, exc: Exception):
        return error(req, 422, "VALIDATION", "Check the query, strategy, corpus and limits.")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(WEB / "index.html")

    @app.get("/app.js", include_in_schema=False)
    def script():
        return FileResponse(WEB / "app.js", media_type="text/javascript")

    @app.get("/style.css", include_in_schema=False)
    def style():
        return FileResponse(WEB / "style.css")

    @app.get("/health")
    def health():
        return {"status": "live", "version": app.version}

    @app.get("/ready")
    def readiness():
        return {"status": "ready", **ready}

    @app.get("/v1/experiments")
    def experiments():
        runs = []
        for split in ("development", "held-out"):
            path = Path("experiments") / f"retrieval-{split}.json"
            if path.is_file():
                run = json.loads(path.read_bytes())
                if run["dataset_manifest_id"] == data.manifest_id:
                    runs.append(
                        {k: run[k] for k in ("split", "sample_count", "results", "config_id")}
                    )
        output = {"runs": runs}
        path = Path("experiments/v2-audit.json")
        if learned and path.is_file():
            record = json.loads(path.read_bytes())
            if record["dataset"] == data.manifest_id and (
                record["policies"]
                == {"v1": verifier.policy.identity, "v2": learned.policy.identity}
            ):
                output["audit"] = {
                    k: {
                        field: v[field]
                        for field in (
                            "n",
                            "accuracy",
                            "citation_precision",
                            "any_complete_rationale",
                            "ms",
                        )
                    }
                    for k, v in record["scores"].items()
                }
        return output

    def perform(req: Request, body: Query, operation):
        if body.corpus_id != name:
            return error(req, 404, "SCOPE", "Corpus unavailable.")
        if not compute.acquire(blocking=False):
            return error(req, 429, "BUSY", "Another local inference is running.")
        try:
            return operation()
        finally:
            compute.release()

    @app.post("/v1/search")
    def search(req: Request, body: Search):
        def execute():
            ranks, times = engine.stages(body.query, stop=body.strategy)
            hits = [
                {**asdict(h), "title": data.resolve(h.span_id).title}
                for h in ranks[body.strategy][: body.top_k]
            ]
            return {"results": hits, "stage_ms": times, "dataset_manifest_id": data.manifest_id}

        return perform(req, body, execute)

    @app.post("/v1/answers")
    def answers(req: Request, body: Check):
        start = perf_counter()
        cookie = req.cookies.get(SESSION, "")
        if not re.fullmatch("[0-9a-f]{64}", cookie):
            cookie = secrets.token_hex(32)
        request_key = fingerprint(body.model_dump())
        cached = reports.repeat(cookie, request_key)
        if cached is not None:
            return Response(
                cached,
                media_type="application/json",
                headers={
                    "X-Report-Cache": "hit",
                    "Server-Timing": f"cache;dur={(perf_counter() - start) * 1000:.2f}",
                },
            )

        def execute():
            active = learned if body.verifier == "v2" else verifier
            if active is None or (body.verifier == "v2" and body.strategy != "hybrid"):
                raise ValidationError("V2 requires SciFact and hybrid search.")
            result = answer(engine, active, body.query, body.evidence_budget, body.strategy)
            payload = encode(result)
            reports.put(cookie, result["report_id"], request_key, payload)
            response = Response(
                payload,
                media_type="application/json",
                headers={
                    "X-Report-Cache": "miss",
                    "Server-Timing": f"inference;dur={(perf_counter() - start) * 1000:.2f}",
                },
            )
            response.set_cookie(SESSION, cookie, httponly=True, samesite="strict")
            return response

        return perform(req, body, execute)

    @app.post("/v2/review")
    def second_reading(req: Request, body: ReviewRequest):
        raw = reports.get(req.cookies.get(SESSION, ""), body.report_id)
        if raw and review_model:
            for card in json.loads(raw)["claims"]:
                for citation in card["citations"]:
                    if citation["citation_id"] != body.citation_id:
                        continue
                    if not compute.acquire(blocking=False):
                        return error(req, 429, "BUSY", "Another inference is running.")
                    try:
                        return review(
                            review_model, card["claim"], citation["quote"], citation["stance"]
                        )
                    except Exception:
                        return error(
                            req, 503, "REVIEW", "Local review unavailable. Report unchanged."
                        )
                    finally:
                        compute.release()
        return error(req, 404, "SCOPE", "Review unavailable in this session.")

    @app.get("/v1/evidence/{span_id}")
    def evidence(req: Request, span_id: str):
        try:
            p = data.resolve(span_id)
        except ValidationError:
            return error(req, 404, "SCOPE", "Evidence unavailable.")
        return {**p.record(data.source), "text": p.text, "title": p.title}

    @app.get("/v1/reports/{report_id}")
    def report(req: Request, report_id: str, download: bool = False):
        raw = reports.get(req.cookies.get(SESSION, ""), report_id)
        if raw is None:
            return error(req, 404, "SCOPE", "Report unavailable in this session.")
        headers = (
            {"Content-Disposition": f'attachment; filename="evidence-{report_id[:12]}.json"'}
            if download
            else {}
        )
        return Response(raw, media_type="application/json", headers=headers)

    return app
