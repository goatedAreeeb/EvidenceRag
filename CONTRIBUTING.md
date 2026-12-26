# Contributing to EvidenceRAG

## Development lifecycle

1. Open a feature branch for a scoped milestone (e.g., `feat/gate-1-data-pipeline`).
2. Link the relevant PRD requirement and expected acceptance test.
3. Implement code, then run its test and lint/format checks once tooling is configured.
4. Record experimental configuration and results when relevant.
5. Review for secrets, data leakage, licenses, error states and reproducibility.
6. Commit a coherent change with a descriptive message; use actual authorship. GitHub pushes and publishing require confirmed account access and authorization.

### Suggested commit messages

- `docs: define dataset and evaluation protocol`
- `feat: add initial reproducible baseline`
- `test: cover validation and failure paths`
- `perf: benchmark the optimized inference path`

Keep downloaded data, private logs, credentials, weights and generated caches outside Git. Keep `docs/ARCHITECTURE_DECISIONS.md` current and use the PR template. Follow the [local checks](README.md#run-locally) and run the separate [SciFact replay](README.md#reproduce-the-scifact-baseline) after changes to ingestion, ranking or evaluation. Preserve the original reference when comparing a new configuration.
