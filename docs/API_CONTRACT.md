# EvidenceRAG — Proposed API Contract

**Status:** Proposed planning document v0.1 · implementation not yet started

Implementation does not yet exist. These are target interfaces for Gate 1 onward. Use Pydantic/OpenAPI-generated schemas in implementation and update this document upon interface review. Keep versions and contracts stable after clients depend on them.

## Endpoints

| Method | Path | Input (illustrative shape) | Success response (illustrative) | Constraints |
| --- | --- | --- | --- | --- |
| POST | /v1/corpora/{id}/index-jobs | {manifest_version,config_id} | 202 {job_id,status} | authorized local corpus; async |
| POST | /v1/search | {query,corpus_id,top_k,strategy} | 200 {results,stage_metrics} | bounded top_k and request length |
| POST | /v1/answers | {query,corpus_id,evidence_budget} | 200 {report_id,claims,citations,status} | explicit insufficient-evidence status |
| GET | /v1/evidence/{span_id} | path id | 200 {text,source,offset,version} | only corpus-authorized spans |
| GET | /v1/reports/{report_id} | path id | 200 evidence dossier | scope reports to requester |
| POST | /v1/eval-runs | {config_id,split_id} | 202 {run_id} | admin/developer-only benchmark job |

### Common endpoints

- `GET /health`: liveness only; return status and service version without secrets.
- `GET /ready`: dependency readiness with safe status; non-ready dependency triggers HTTP 503.
- Long jobs return a job/run identifier and safe status. Define corresponding status endpoints during implementation. Job operations support bounded timeouts and cancellation where practical.

## Standard error shape

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Input did not satisfy the request schema.",
    "request_id": "example-request",
    "retryable": false
  }
}
```

## HTTP behavior

| Code | Meaning |
| --- | --- |
| 400 | Semantically invalid request |
| 401 / 403 | Missing authentication or disallowed operation, when access controls are configured |
| 404 | Unknown or inaccessible identifier |
| 409 | Conflict, duplicate operation or invalid state transition |
| 413 | Request exceeds configured size |
| 422 | Schema validation error |
| 429 | Rate or request-budget limit reached |
| 503 | Required dependency unavailable |
| 500 | Unexpected failure; never disclose stack trace or secrets |

Validate length, type, identifiers, state and permissions. Scope private results, protect artifact endpoints from path traversal, set bounded request timeouts, and document pagination and idempotency semantics. Async status must expose failure/partial/cancelled states rather than silently completing. For compatibility-oriented endpoints, document any deviation from standard provider schemas.

### Contract testing

For each implemented endpoint, add schema validation for success and error, invalid IDs, limits, authorization scope, and repeat/retry behavior if applicable. Generate OpenAPI specification from code once running; do not claim the illustrative table is executable.
