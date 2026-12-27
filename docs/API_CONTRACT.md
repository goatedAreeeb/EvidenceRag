# EvidenceRAG local API v1

Start from the project root with `python -m evidencerag.api`. The process loads and validates one corpus and its indexes before accepting requests at http://127.0.0.1:18765. Use `--dataset fixture` for synthetic examples. The server serves its own viewer and exposes input schemas at `/openapi.json`. The [contract tests](../tests/research/test_api.py) exercise real inference.

| Method | Path | Result |
| --- | --- | --- |
| GET | /health | Liveness and API version |
| GET | /ready | Loaded corpus ID, count, dataset and policy IDs, models |
| POST | /v1/search | Ranked document and span IDs, titles, scores and cumulative stage timings in ms |
| POST | /v1/answers | Query, routing trace, findings with citations, limitations, model revisions and report digest |
| GET | /v1/evidence/{span_id} | Title, original text, sections, SHA-256, source URI and source version |
| GET | /v1/reports/{report_id} | Identical report bytes for the requesting session. Add `?download=true` for attachment |
| GET | /v1/experiments | Recorded retrieval comparisons matching the loaded manifest |

```json
{"query":"Sensors measured snow depth and wind above the tree line.","corpus_id":"fixture","strategy":"hybrid","evidence_budget":20}
```

POST this example to `/v1/answers` when using the synthetic corpus. For search replace `evidence_budget` (4–20, default 20) with `top_k` (1–20, default 10). Search slices a fixed 20-candidate list. Answers split the requested budget across planned steps. Both accept `bm25`, `dense`, `hybrid` (default) and `reranked`. Use 1–2,048 characters and at most four clauses or two explicit hops. Reports have status complete, partial or abstained. Inspect individual claims for conflict, contradiction, support, insufficient evidence or a retrieval-only reason. Offsets count Unicode code points from zero, end exclusive, in title + LF + abstract. The report ID hashes the canonical JSON body before the ID is attached.

## Limits and errors

Send same-origin JSON with a known content length up to 16 KiB. Only one inference runs at a time. A 30-second response deadline does not forcibly interrupt CPU work. The server retains the 64 latest reports across all sessions in process memory. Repeat requests compute again. Report access requires an HttpOnly SameSite=Strict cookie. Closing the server clears reports. This local tool has no user accounts. Avoid shared machines, private inputs and network exposure.

Application errors contain `error.code`, `message`, `request_id` and `retryable`. Typical statuses include 403 (origin), 404 (scope or missing ID), 413 (size), 415 (media), 422 (validation), 429 (busy), 500 (internal) and 504 (timeout). Uvicorn may separately reject excess connections with 503. Missing weights or invalid indexes prevent startup. Indexing and evaluation remain explicit CLI operations to keep the held-out split and filesystem inaccessible to browser requests.
