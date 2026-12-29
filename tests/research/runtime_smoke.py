"""Exercise a cold start and serial invocations through the actual Python Lambda client."""

import json
import os
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from evidencerag.core import fingerprint, sha256, unique_fields
from evidencerag.ingest.manifest import Dataset, load_dataset

ROOT = "/2018-06-01/runtime/invocation"
MEMORY_MB = 3008
TIMEOUT = 60
SAMPLE = "Sleep deprivation impairs memory."
CITED = "Physical activity is associated with lower blood pressure."
# Observed link on both target runtimes. This checks reproducibility, not scientific truth.
CITED_LINK = ("11071351", 4, "3bba9feeafe435ca49c56fe5c9e6134cdaccb299adbc06bc584d13495c565857")


def validate_report(
    data: Dataset, event: dict, response: dict, policy: str, retrieval: str
) -> None:
    report = response.get("report", {})
    body = {k: v for k, v in report.items() if k != "report_id"}
    if (
        response.get("status") != "ok"
        or report.get("report_id") != fingerprint(body)
        or report["dataset_manifest_id"] != data.manifest_id
        or report["corpus"] != data.source.name
        or report["corpus"] != event["corpus_id"]
        or report["verification_id"] != policy
        or report["retrieval_id"] != retrieval
        or report["query"] != event["query"]
        or report["trace"]["strategy"] != event["strategy"]
        or report["trace"]["budget"] != event["evidence_budget"]
    ):
        raise RuntimeError("Invalid report identity or configuration.")
    (claim,) = report["claims"]
    (step,) = report["trace"]["steps"]
    hits = {hit["span_id"]: hit["document_id"] for hit in step["hits"]}
    if (
        claim["claim"] != event["query"]
        or len(hits) != event["evidence_budget"]
        or len(step["hits"]) != len(hits)
        or report["trace"]["candidates"] != len(hits)
    ):
        raise RuntimeError("Unexpected claim or retrieval result.")
    for span, doc in hits.items():
        if data.resolve(span).document_id != doc:
            raise RuntimeError("Foreign candidate.")
    citations = claim["citations"]
    if event["query"] == SAMPLE:
        if citations or claim["verdict"] != "insufficient" or report["status"] != "abstained":
            raise RuntimeError("Expected the abstention example.")
        return
    if not citations or report["status"] != "complete":
        raise RuntimeError("Expected a citable report.")
    if event["query"] == CITED and [
        (c["document_id"], c["sentence"], c["quote_sha256"]) for c in citations
    ] != [CITED_LINK]:
        raise RuntimeError("The reference evidence changed.")
    sides = {c["stance"] for c in citations}
    verdict = "conflict" if len(sides) > 1 else next(iter(sides))
    if not sides <= {"support", "contradiction"} or claim["verdict"] != verdict:
        raise RuntimeError("Verdict does not match citations.")
    for c in citations:
        span, start, end = c["span_id"], c["start"], c["end"]
        text = data.resolve(span).text
        digest = sha256(c["quote"].encode())
        identity = [
            data.manifest_id,
            policy,
            event["query"],
            span,
            start,
            end,
            digest,
            c["stance"],
            c["confidence"],
        ]
        if (
            span not in hits
            or c["document_id"] != hits[span]
            or not 0 <= start < end <= len(text)
            or text[start:end] != c["quote"]
            or c["quote_sha256"] != digest
            or c["citation_id"] != fingerprint(identity)
        ):
            raise RuntimeError("Citation does not resolve to the retrieved source.")


def check(invoke: Callable[[dict], dict]) -> None:
    audit = json.loads(Path("experiments/v2-audit.json").read_bytes())
    retrieval = json.loads(Path("experiments/retrieval-held-out.json").read_bytes())["config_id"]
    data = load_dataset("scifact")
    ready = invoke({"operation": "ready"})
    if data.manifest_id != audit["dataset"] or ready != {
        "status": "ready",
        "documents": 5183,
        "manifest": data.manifest_id,
        "verifiers": audit["policies"],
    }:
        raise RuntimeError("Readiness differs from the reviewed configuration.")
    for policy, query in (("v1", SAMPLE), ("v2", SAMPLE), ("v2", CITED)):
        event = {
            "corpus_id": "scifact",
            "query": query,
            "strategy": "hybrid",
            "verifier": policy,
            "evidence_budget": 20,
        }
        validate_report(data, event, invoke(event), ready["verifiers"][policy], retrieval)
    if invoke({"corpus_id": "fixture", "query": SAMPLE}) != {
        "status": "error",
        "code": "INVALID_REQUEST",
    }:
        raise RuntimeError("Foreign corpus was not rejected.")


class RuntimeAPI(HTTPServer):
    """Exactly one outstanding invocation, with a fresh request ID and deadline."""

    timeout = 0.25
    client: subprocess.Popen

    def invoke(self, event: dict) -> dict:
        self.request_id = str(uuid.uuid4())
        self.payload = json.dumps(event).encode()
        self.delivered = False
        self.response: dict | None = None
        deadline = time.monotonic() + TIMEOUT
        while self.response is None:
            if time.monotonic() >= deadline or self.client.poll() is not None:
                raise RuntimeError("Runtime stopped or exceeded its deadline.")
            self.handle_request()
        return self.response


class Runtime(BaseHTTPRequestHandler):
    server: RuntimeAPI
    timeout = 5

    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        api = self.server
        if self.path != ROOT + "/next" or api.delivered:
            self.send_error(404)
            return
        api.delivered = True
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(api.payload)))
        self.send_header("Lambda-Runtime-Aws-Request-Id", api.request_id)
        self.send_header("Lambda-Runtime-Deadline-Ms", str(int((time.time() + TIMEOUT) * 1000)))
        self.send_header(
            "Lambda-Runtime-Invoked-Function-Arn",
            "arn:aws:lambda:us-east-1:000000000000:function:local",
        )
        self.end_headers()
        self.wfile.write(api.payload)

    def do_POST(self) -> None:
        api = self.server
        length = int(self.headers.get("Content-Length", "0"))
        if (
            api.delivered
            and self.path == f"{ROOT}/{api.request_id}/response"
            and 0 < length <= 256 * 1024
        ):
            api.response = json.loads(self.rfile.read(length), object_pairs_hook=unique_fields)
        else:
            # Never echo an initialization error, exception payload or document in CI.
            api.response = {}
        self.send_response(202)
        self.send_header("Content-Length", "0")
        self.end_headers()


def main() -> None:
    with RuntimeAPI(("127.0.0.1", 0), Runtime) as server:
        env = {
            **os.environ,
            "AWS_LAMBDA_RUNTIME_API": f"127.0.0.1:{server.server_port}",
            "AWS_LAMBDA_FUNCTION_NAME": "local",
            "AWS_LAMBDA_FUNCTION_VERSION": "$LATEST",
            "AWS_LAMBDA_FUNCTION_MEMORY_SIZE": str(MEMORY_MB),
            "AWS_REGION": "us-east-1",
            "LAMBDA_TASK_ROOT": os.getcwd(),
        }
        server.client = subprocess.Popen(
            [sys.executable, "-m", "awslambdaric", "evidencerag.api.private.handler"], env=env
        )
        try:
            check(server.invoke)
            print("Lambda client passed readiness, V1/V2, citation and corpus isolation checks.")
        finally:
            server.client.kill()
            server.client.wait(timeout=5)


if __name__ == "__main__":
    main()
