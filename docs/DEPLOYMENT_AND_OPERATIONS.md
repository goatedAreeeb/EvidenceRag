# EvidenceRAG — Deployment and Operations Plan

**Status:** Local Gate 1 CLI verified. Service deployment remains proposed.

## Environments

**Proposed local deployment:** Local API, one vector store and web interface; indexes built as explicit jobs. Run search and evidence-linked answer smoke tests using a small permitted sample corpus. Keep data and indexes outside Git.

| Environment | Purpose | Controls |
| --- | --- | --- |
| Developer | Fast unit/contract tests and small fixtures | No paid providers or real external actions; safe local defaults |
| Local demo | Reproducible full workflow | Explicit dependencies, readiness, pinned config, authorized inputs |
| Evaluation | Frozen benchmark and controlled load | Separate split/config manifests; named hardware; logged outcomes |
| Hosted demo (optional) | Portfolio evaluation after explicit approval | Reviewed credentials, data/license scope, budget, access and rollback |

## Local operations

Use the [verified commands](../README.md#run-locally) from the repository root. A fixture query for `coastal rainfall` returns document 101 first. An empty match set is a valid retrieval outcome. Validation and I/O errors exit with code 1. CLI usage errors exit with code 2. A failed benchmark publishes no completed run. For an input mismatch, restore the [pinned source](DATASET_CARD.md) and rerun the replay. No server or database migration is required.

## Deployment plan

1. Retain pinned runtime and build versions for the baseline.
2. Keep the offline fixture available as a smoke test.
3. Add documented commands for test, train/index/benchmark, API, UI and local Compose startup when those components exist.
4. Run fast mocked smoke tests first; real model/large data runs are explicit.
5. Verify readiness endpoint, example workflow and graceful failure with a dependency unavailable.

No commands claiming that an absent executable or Compose file already runs are included here. Fill in exact verified commands after implementation.

## Monitoring

- Request/run ID, type/status, model/data/config revision, stage latency, and error category.
- Health/readiness, resource consumption where measurable, success/error/timeout counters.
- Domain metrics from [EVALUATION_AND_TEST_PLAN.md](EVALUATION_AND_TEST_PLAN.md); avoid committing raw inputs to telemetry.
- Review thresholds using observed local baselines and intended capacity. Record alert owner/reason; a simulated alert is not production validation.

## Release and rollback

Pin app image/dependencies and artifact signatures/config; maintain previous known-good version in local registry or reproducible tag. Test migration on disposable data, record backup/recovery assumptions, and confirm artifact schema compatibility. For failure, stop new work, revert to previous compatible config/model, rerun smoke test and review run logs.

## Cost and hosting guardrails

Do not activate paid services or public hosting without user's authorization and a stated budget. Start from local/mock/simulation and bounded sample workloads. Record hosting and API cost assumptions separately from measured usage. Avoid secrets in frontend bundles.
