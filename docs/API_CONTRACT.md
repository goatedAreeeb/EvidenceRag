# EvidenceRAG API

Start from the project root with `python -m evidencerag.api`. The process loads and validates one corpus and its indexes before accepting requests at http://127.0.0.1:18765. Use `--dataset fixture` for synthetic examples. The server serves its own viewer and exposes input schemas at `/openapi.json`. The [contract tests](../tests/research/test_api.py) exercise real inference.

| Method | Path | Result |
| --- | --- | --- |
| GET | /health | Liveness and API version |
| GET | /ready | Loaded corpus ID, count, dataset and policy IDs, models |
| POST | /v1/search | Ranked document and span IDs, titles, scores and cumulative stage timings in ms |
| POST | /v1/answers | Query, routing trace, findings with citations, limitations, model revisions and report digest |
| GET | /v1/evidence/{span_id} | Title, original text, sections, SHA-256, source URI and source version |
| GET | /v1/reports/{report_id} | Identical report bytes for the requesting session. Add `?download=true` for attachment |
| GET | /v1/experiments | Verified retrieval runs, V1 held-out confusion matrix and paired development outcomes when available |
| POST | /v2/review | Optional second reading of one citation from this session |

```json
{"query":"Sensors measured snow depth and wind above the tree line.","corpus_id":"fixture","strategy":"hybrid","evidence_budget":20}
```

POST this example to `/v1/answers` when using the synthetic corpus. For search replace `evidence_budget` (4–20, default 20) with `top_k` (1–20, default 10). Search slices a fixed 20-candidate list. Answers split the requested budget across planned steps. Both accept `bm25`, `dense`, `hybrid` (default) and `reranked`. Use 1–2,048 characters and at most four clauses or two explicit hops. Reports have status complete, partial or abstained. Inspect individual claims for conflict, contradiction, support, insufficient evidence or a retrieval-only reason. Offsets count Unicode code points from zero, end exclusive, in title + LF + abstract. The report ID hashes the canonical JSON body before the ID is attached.

## Recorded experiments

`runs` is always a list. Each run requires a reviewed canonical JSON digest, corpus and retrieval configuration. The optional `held_out` matrix requires the corresponding retrieval run and V1 policy. Rows are reference labels and columns are predictions. The optional `audit` requires a matching index, corpus, both policies, a matching retrieval configuration and the [paired aggregate](../experiments/decision-audit.json) bound to the original internal audit. Missing, oversized, malformed or changed records suppress affected results. The fixture returns an empty list of runs.

For each audited version, `answered = joint + label_only + wrong` and `n = answered + abstained + conflicts`. Only `joint` requires both the correct direction and one complete annotated evidence group. The `complete` count also includes `complete_in_conflicts`. The top-level `accuracy_interval` gives the original paired accuracy change and 95% limits as proportions. `always_abstain_correct` gives the number of reference labels matched by always abstaining. See the [audit report](../experiments/DECISION_AUDIT.md) for denominators and limitations.

The viewer limits historical decision counts beside reports to a single SciFact claim with hybrid search and a 20-document budget. The internal audit bypassed routing. Its rates describe historical inputs and do not calibrate the current prediction. Failure to load measurements leaves the report and its export intact. The [offline preview](../README.md#explore-the-recorded-results-offline) uses the same reviewed aggregates without loading a live model and requires all source files to match.

## V2 options

The answer body accepts `verifier` with values `v1` (default) or `v2`. V2 requires SciFact and hybrid search. The comparison used 20 papers and a single claim. Smaller budgets and routed requests do not inherit those results. The report schema stays `evidencerag.v1`. Inspect `verification_id` and `verification_policy.version` for the actual policy. V2 confidence is a ranking score. Readiness adds nullable `v2_verification_id` and `review_model`.

When started with `--review-model`, send only the original `report_id` and `citation_id` to `/v2/review`. The server obtains the claim and quote from the session report. The response has `model`, `stance`, `outcome` and nullable `input_tokens` and `output_tokens`. A withheld vote asks for inspection. Missing reports, disabled review and unavailable citations return 404. Model errors return a generic 503. The original dossier is unchanged. This route does not accept URLs, prompts, evidence text or model names.

## Limits and errors

Send same-origin JSON with a known content length up to 16 KiB. Only one inference runs at a time. A 30-second response deadline does not forcibly interrupt CPU work. The server holds up to 64 reports across sessions. Reads expire 15 minutes after creation. Entries are removed on the next store access. Identical validated request bodies in the same session reuse the original bytes. The `X-Report-Cache` and `Server-Timing` headers distinguish hits and misses. Report access requires an HttpOnly SameSite=Strict cookie. Closing the server clears reports. The viewer has no user accounts. Avoid shared machines, private inputs and network exposure. Direct private Lambda calls use the [stateless contract](PRIVATE_AWS.md).

Application errors contain `error.code`, `message`, `request_id` and `retryable`. Typical statuses include 403 (origin), 404 (scope or missing ID), 413 (size), 415 (media), 422 (validation), 429 (busy), 500 (internal) and 504 (timeout). Uvicorn may separately reject excess connections with 503. Missing weights or invalid indexes prevent startup. Indexing and evaluation remain explicit CLI operations to keep the held-out split and filesystem inaccessible to browser requests.
