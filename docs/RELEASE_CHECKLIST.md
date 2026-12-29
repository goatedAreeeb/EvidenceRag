# EvidenceRAG release evidence

## V2 private release candidate

- [x] Commit [420b654](https://github.com/goatedAreeeb/EvidenceRag/commit/420b6540c2a0f25beccf95a599e6a9d0a6afc3c0) passed the [offline suite](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52337586410), [clean viewer and browser checks](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52337586238), [Linux image tests](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52337586200), [candidate screen](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52337586179) and [Qwen review](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52337586225).
- [x] Local verification passed 38 lightweight tests, 26 research and API tests, and one full-corpus test. The image exercised both verifiers with networking disabled. The real Lambda runtime client exchanged an event with a local stub.
- [x] [Measured results](../experiments/V2_RESULTS.md) include the grouped split, uncertainty, failures, model digests, runtime, repeat requests and the two different Qwen outcomes. Audit source hashes were rechecked.
- [x] On 29 December 2026 the [private deployment](PRIVATE_AWS.md) matched its pinned image digest and passed [five warm checks](../experiments/PRIVATE_INFERENCE.md) covering readiness, both policies, citation identity and corpus isolation. The function had no URL. V1 remains the default.
- [x] Commit [9dab96b](https://github.com/goatedAreeeb/EvidenceRag/commit/9dab96b5f148839e3fbce12dba137ec4601adb91) passed [Windows and Linux checks](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52482983305), [browser and full index checks](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52482983303) and the [3,008 MB runtime replay](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52482983332). Local verification passed 39 lightweight tests, 27 research and API tests, the full-corpus smoke test and the development ranking replay. The image publisher was skipped.
- [ ] Initial readiness incurred two 60-second timeouts. Verify startup reliability before relying on the private trial for unattended use.
- [ ] The internal comparison missed its joint improvement criterion. Keep V2 opt-in pending independent verification, including hard negatives and expert review.
- [ ] Public or multi-tenant service, full-text ingestion and broad scientific use remain outside the private trial. There is no new Llama benchmark or new external human evaluation.

## V1 local portfolio release

Review date 27 December 2026. Scope covers the local application, authorized SciFact study, code and documentation on [main](https://github.com/goatedAreeeb/EvidenceRag). A hosted service, package publication, full-text extension and additional model training remain outside this scope.

## Product and research

- [x] All six P0 requirements and all four P1 requirements have [linked acceptance evidence](EVALUATION_AND_TEST_PLAN.md#requirements-traceability).
- [x] The [BM25 baseline](../experiments/GATE_1_BM25.md) and [development comparison](../experiments/GATE_2_RETRIEVAL.md) precede the preregistered [test protocol](../experiments/STUDY_PROTOCOL.md).
- [x] The [study report](../experiments/GATE_6_EVALUATION.md) gives sample counts, hardware, source revisions, token counts, timings, ablations, uncertainty and failure cases. The joint improvement hypothesis failed.
- [x] The [independent audit](../tests/research/audit_run.py) checked 24,000 ranked hits and 2,100 claim rows. Human evidence judgments come from SciFact. There was no new manual review.

## Engineering

- [x] The [setup guide](RESEARCH_SETUP.md) and [launcher](../infra/start.ps1) distinguish current application dependencies from the original study environment.
- [x] [Windows and Linux](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52072896156) exercise the locked lightweight CLI and 34 fast tests. The local development replay, 18 model and API tests and the full-corpus smoke test also passed.
- [x] [Chrome](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52072896210) exercised a clean install, keyboard submission, exact quote inspection, downloads, errors and abstention at 390 and 1,280 pixels on the synthetic corpus. The same workflow acquired the verified archives, built the 5,183-document index from scratch, tested the complete API and opened the mobile dashboard and two-hop source inspector. The Windows in-app browser timed out reaching the sandbox listener. Local in-process checks and a real loopback server in CI provided separate verification.
- [x] [API tests](../tests/research/test_api.py) cover validation, report isolation, deadlines and sanitized errors. [Source tests](../tests/contract/test_sources.py) cover incomplete or corrupt inputs.
- [x] [API](API_CONTRACT.md), [architecture](TECHNICAL_DESIGN.md), [model manifest](../data/manifests/research.json), [data provenance](DATASET_CARD.md) and [rollback instructions](DEPLOYMENT_AND_OPERATIONS.md) reflect the implementation.

## Security and distribution

- [x] The [security review](SECURITY_AND_PRIVACY.md) records trust assumptions, historical dependency findings and residual risks. The scan found no known advisory records for the ten direct application pins. Tests and inference use no paid providers.
- [x] The release file list was scanned for credential patterns and private paths. The source tree excludes raw SciFact data, local reports, environment files containing secrets, large model weights and cached vectors.
- [x] [Licensing and attribution](DATASET_CARD.md) and [model terms](RESEARCH_SETUP.md) were reviewed for local use. No redistribution of third-party papers or weights is included. No open-source code license was selected on the owner's behalf.

## GitHub and portfolio

- [x] The owner authorized the push to goatedAreeeb/EvidenceRag. The connected GitHub identity and target were checked and the remote branch was verified after updates. No global Git settings were changed.
- [x] [History](https://github.com/goatedAreeeb/EvidenceRag/commits/main/) records the staged implementation, testing fixes, evaluation freeze and findings. The [README](../README.md) includes installation, measured results and limitations.
- [x] [Viewer CI artifacts](https://github.com/goatedAreeeb/EvidenceRag/actions/workflows/viewer.yml) provide browser screenshots. They expire after 30 days and can be regenerated by running the workflow.
- [x] Portfolio claims are limited to the measured evidence. A defensible summary is “Built a local evidence viewer for 5,183 abstracts and measured 84.6% Recall@10 on 300 held-out queries. Reported 40.0% claim accuracy and inspected citation failures.”
