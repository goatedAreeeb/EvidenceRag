# EvidenceRAG engineering review

30 December 2026 · Review of the [previous release](https://github.com/goatedAreeeb/EvidenceRag/tree/475c536e112794780ad5c469ac91c78d33853236) and the [audit and viewer changes](https://github.com/goatedAreeeb/EvidenceRag/commit/02880dfd55540adc725a74be301a0ab1abb5b812)

**Verdict** · I would interview the author for an applied retrieval or evaluation role. I would decline a proposal to rely on the verdicts for unattended research. The central weakness is the gap between finding a relevant paper and giving a defensible answer. The second is the absence of evidence that a researcher makes better decisions or saves time with this tool.

## Three hiring perspectives

**Senior AI engineer.** I would ask the author to trace a missed contradiction from candidate selection to the final decision. V2 finds 4 of 27 contradictions in the [internal audit](../experiments/V2_RESULTS.md) and incorrectly chooses support on 27 of the 64 insufficient cases. One-citation-per-side limits multi-sentence reasoning, but only five evidence-bearing cases require multiple sentences in every gold alternative. The bigger research question is why the pipeline fails on claims with an available single-sentence rationale. We need stage-by-stage measurements before choosing the next model.

**Technical recruiter.** The most compelling portfolio story is the discovery that a measurable retrieval improvement failed to improve verdicts. The original setup required installing models to see the dashboard, while CI screenshots expire. The [offline preview](../README.md#explore-the-recorded-results-offline) now lets a reviewer compare the outcomes with Python alone. Lead with the 23/83 result, an inspectable citation, and a failure. A private cloud endpoint offers little value to a reviewer who cannot access it.

**Engineering manager.** The useful initial product is a single-reader source inspection tool. There is no evidence yet for time saved, review accuracy, concurrent service capacity or a dependable cold-start budget. Keep V2 opt-in. Require independent evidence of benefit and an agreed operational target before investing in hosting.

## Evidence by dimension

| Dimension | Finding and consequence |
|---|---|
| Technical depth | [Rank fusion](../src/evidencerag/retrieval/engine.py), [two fitted logistic models](../src/evidencerag/verify/learned.py) and grouped evaluation show real engineering choices. The [planner](../src/evidencerag/routing/planner.py) splits explicit phrases and carries title terms into a second search. Four route fixtures do not establish multi-hop reasoning quality. |
| Real-world usefulness | Exact quotes, source context and exports help a reader inspect claims. The corpus is a fixed collection of 5,183 abstracts. No observed reader study establishes that this workflow outperforms ordinary search. The most serious risk is a plausible but unsupported verdict. |
| Architecture and scalability | [Dense search](../src/evidencerag/index/dense.py) scans the embedding matrix and fully sorts scores. This is reasonable at the measured size. [One inference lock](../src/evidencerag/api/routes.py) protects CPU work. In the [burst test](../experiments/DECISION_AUDIT.md#can-the-dashboard-still-respond-during-inference), 15 of 20 requests received HTTP 429. [Session storage](../src/evidencerag/api/reports.py) is process-local, capped at 64 reports for 15 minutes. Multiple workers would need a report access strategy. |
| AI evaluation and performance | [Held-out V1](../experiments/GATE_6_EVALUATION.md) reached .846 Recall@10, but its 120/300 label matches trail the retrospective constant-support reference of 124/300. The reranker reduced nDCG@10 from .7003 to .6107. In a separate internal audit V2 recovered more rationales, while the accuracy interval crossed zero. [Only 23/150 inputs](../experiments/DECISION_AUDIT.md) got a correct direction with a complete rationale. |
| Reliability and errors | Citation validation, session isolation, bounded inputs, explicit conflicts and overload responses reduce silent failures. A timeout does not terminate CPU work. A valid quote can still be irrelevant. The [new checks](../tests/unit/test_dashboard.py) suppress mismatched snapshots and verify that independent results survive missing files. |
| User experience | The [viewer](../web/src/app.js) exposes context, ratings and search steps. Historical outcome counts now accompany comparable single-claim reports. Readers still see the model's answer before rating a quote, introducing possible anchoring. Existing ratings cannot substitute for blinded evaluation. |
| Deployment readiness | [Private inference checks](../experiments/PRIVATE_INFERENCE.md) recorded two 60-second timeouts before five warm checks passed on an earlier revision. A container smoke test exercises packaging. Repeat cold starts, sustained load, operational monitoring and a recovery target remain unproven. |
| Documentation and reproducibility | Protocols, source digests and negative results make the studies inspectable. The historical research stack differs from the viewer environment. A fresh checkout verifies aggregate arithmetic and builds the dashboard. Exact prediction replay requires [locally retained rows](../experiments/DECISION_AUDIT.md#reproduction-and-provenance). |
| Differentiation | Combining lexical search, embeddings and a web UI is easy to replicate. The distinguishing work is linking verdicts to sentence offsets, separating conflicts from usable answers, and publishing a failed hypothesis with traceable evidence. There is no demonstrated advantage over a human using ranked search. |

## Ranked work

Effort estimates are engineering days for one contributor, excluding reviewer recruitment and data permissions. Priority reflects expected impact, dependencies and how soon a claim can be tested. Only the first two items were implemented in this review.

| Rank | Change | Impact | Effort | Dependency and evidence required |
|---:|---|---|---|---|
| 1 | **Implemented** · Measure correct verdicts with complete rationales, separate conflicts and expose errors alongside comparable reports | Very high | 1–2 days | Saved paired predictions and licensed annotations. Reconcile both score summaries, all 150 pairs and bootstrap groups. [Replay](../eval/evidence_audit.py) |
| 2 | **Implemented** · Replace the hand-entered confusion matrix and make the same benchmark view available offline | High | 1 day | Reviewed aggregates from rank 1. Test stale, missing and altered data, both screen widths, keyboard switching and recovery after a failed load. [Browser checks](../tests/browser/viewer.py) |
| 3 | Build an independently judged test of reader benefit and evidence quality | Very high | 5–10 days plus review | Obtain permission for fresh claims and reviewers. Freeze a protocol and sample-size rationale. Separate development and evaluation by paper. Include number swaps, negation, insufficient evidence and paraphrases. Blind two reviewers, adjudicate disagreements, then compare time and correct evidence selection against ranked search in randomized order. |
| 4 | Attribute errors by pipeline stage and improve abstention on hard negatives | Very high | 3–6 days | Use fit data or new development examples only. Measure gold document at 20 and 3, sentence inclusion, stance error and threshold loss. Compare against simple baselines at matched coverage. Freeze the policy before rank 3's independent evaluation. Report the precision–coverage trade-off and contradiction recall. |
| 5 | Bound concurrent work and measure recovery on the intended hardware | High for shared use | 3–5 days | Agree on traffic and latency targets first. Test bursts, cancellation, memory, retry behavior, session affinity and repeated cold starts locally. Require explicit approval for new cloud trials. |
| 6 | Test larger indexes before changing retrieval infrastructure | Conditional | 2–4 days | Requires an authorized larger corpus and a latency or memory target. Compare exact and approximate retrieval at matched recall, recording build time and peak memory. Avoid a migration without a measured bottleneck. |

## Verification of the changes

The [implementation commit](https://github.com/goatedAreeeb/EvidenceRag/commit/02880dfd55540adc725a74be301a0ab1abb5b812) passed the following checks.

- **Local replay.** All 300 saved prediction rows across 150 paired development claims matched the recomputed annotation checks and original summaries. A second replay matched the saved aggregate. The generated 35,631-byte HTML matched a second render byte for byte. The [report](../experiments/DECISION_AUDIT.md) documents the commands, CPU and input limitations.
- **Local tests.** 46 lightweight tests, 27 research and API tests, one full-corpus application test and one 743-query development ranking replay passed. Ruff formatting, lint and JavaScript syntax checks passed.
- **[Windows and Linux](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52634043386).** Both environments passed the locked lightweight suite and fixture benchmark. Tampering, missing data and policy drift have regression tests.
- **[Chrome and the full index](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52634043397).** The offline viewer switched policies at 390 and 1,280 pixels with networking disabled. The live SciFact test checked both single-claim notices, excluded the two-hop route from those rates, hid results after a failed request and recovered on retry. Five screenshots were archived. The dependency check found no advisory records for the ten direct application pins.
- **[Linux image](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52634043491).** The offline container passed readiness, both verifiers, citation and corpus isolation checks through the Lambda runtime client. This test did not deploy the image or repeat the AWS cold-start trial.

The clean Linux build produced the same logical index ID and shape (5,183 × 384) as the Windows research setup. The serialized vector hash began with `afa479fd` in CI and `b1810408` in the [historical record](../experiments/retrieval-held-out.json). The logical ID binds configuration, dataset and passage IDs. It does not imply identical vector bytes. The effect on rankings is unmeasured. Treat the dashboard as a record of past experiments, even with matching settings.

**Release decision** · Keep the existing models, thresholds and default. The audit improved what can be measured and inspected. It did not raise accuracy. No changes were made to the protected evaluation, live AWS resources or hosting access.
