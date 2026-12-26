# EvidenceRAG — Security, Privacy and Responsible Use

**Status:** Local CLI safeguards implemented at Gate 1. Hosted controls remain proposed.

## Scope and assets

The local CLI assumes a trusted single-user checkout. Only the synthetic fixture and pinned BEIR SciFact snapshot are selectable. The CLI accepts no user file paths or custom download URLs. A SHA-256 mismatch fails closed. The checkout and its manifests must be protected against modification. No server, authentication layer or multi-tenant isolation has been deployed.

Search reads one query from stdin. Its output carries IDs and scores. Only the explicit local resolver prints passage text. Never execute document instructions or redirect sensitive output into logs. [Acquisition tests](../tests/contract/test_sources.py) cover checksum failures, timeouts and partial writes. [CLI tests](../tests/contract/test_cli.py) cover source scope, inert instructions and safe errors.

### Project-specific guardrails

No unlicensed document ingestion; treat passages as untrusted data, prevent retrieval prompt injection and tenant/corpus scope violations; validate citation IDs; redact private documents from logs.

## Threat and abuse cases

| Threat | Control |
| --- | --- |
| Input poisoning or malicious text/files | Schema/type/size validation; treat retrieved/uploaded content as untrusted; decode in bounded context. |
| Unauthorized data access | Restrict records and artifacts by owner/scope; enforce authorization on reads and writes; avoid arbitrary path handling. |
| Credential disclosure | Environment-based secrets, ignore local .env files, sanitize logs/errors, no secrets in Git or examples. |
| Exhaustion and retries | Bounded input length, queue/compute limits, timeouts, rate limits and safe retry/idempotency behavior. |
| Model/data misuse | Document source license, model limitations and data provenance; no hidden test tuning or misleading outputs. |
| Dangerous or expensive external action | Mock/local defaults; explicit approval and budget before paid providers, publication or infrastructure changes. |

### Additional project risk controls

| Risk | Mitigation |
| --- | --- |
| Retrieval relevance mistaken for factual support | Use separate verification evaluation and manual audit. |
| Test-set prompt tuning | Freeze holdout and version all configs. |
| Restricted paper content | Respect corpus license; no unauthorized uploads or redistribution. |
| Slow multi-stage retrieval | Cap budgets, profile stages and expose quality-latency alternatives. |

## Data handling and retention

- Collect only necessary fields, use non-sensitive fixtures, and redact private/user inputs from diagnostics.
- Keep restricted raw data and model weights outside Git; check right to use and redistribute datasets, outputs and dependencies.
- Define artifact retention and deletion behavior before public/hosted deployment. Use per-session or tenant scopes where meaningful.
- Do not retain raw uploaded inputs by default unless needed and explicitly documented.
- Separate developer-only dashboards/benchmark controls from any public demo, and avoid exposing internal paths.

## Release security checklist

- [ ] Authentication/authorization assumptions documented; private routes tested if used.
- [ ] Input and artifact references validated; bounded errors and no stack trace to clients.
- [ ] Secret scan and dependency/vulnerability review performed before publication.
- [ ] Restricted artifacts absent from Git history and public demo.
- [ ] Project-specific guardrails tested.
- [ ] No automatic paid calls, unapproved pushes, production changes or publication.
- [ ] Known limitations and responsible-use scope visible.
