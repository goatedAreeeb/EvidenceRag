# EvidenceRAG — Roadmap and Implementation Backlog

The six V1 gates have [release evidence](RELEASE_CHECKLIST.md). V2 adds a [grouped comparison](../experiments/V2_RESULTS.md), sentence ranking, optional model review, browser ratings, expiring sessions and private inference packaging. The V2 accuracy gate remains open. The next scientific milestone is an independently judged set with hard negatives and multi-sentence evidence.

**Indicative effort:** 4–6 weeks part-time. This is an estimate for the scoped project and must be revised after hardware, data and dependency checks.

## Milestones

| Gate | Milestone | Depends on | Deliverable / exit evidence | Status |
| --- | --- | --- | --- | --- |
| Gate 1 | Corpus + BM25 | None (setup) | Manifest, parser and [official train qrels baseline](../experiments/GATE_1_BM25.md) with overlap exclusions. | Verified locally |
| Gate 2 | Dense + fusion | Gate 1 exit criteria | Embedding index, RRF, reranker and [comparison](../experiments/GATE_2_RETRIEVAL.md). | Verified on development |
| Gate 3 | Claim verifier | Gate 2 exit criteria | Exact citations, support, contradiction and abstention. | [Verification checks](../tests/research/test_verification.py) passed |
| Gate 4 | Adaptive query | Gate 3 exit criteria | Routing and bounded multi-hop experiments. | [Four route cases](../tests/research/test_routes.py) passed |
| Gate 5 | Product | Gate 4 exit criteria | Search/claim inspector, export, invalid-citation and injection tests. | [API tests](../tests/research/test_api.py) passed locally. [Desktop and mobile Chrome](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52072896210) passed |
| Gate 6 | Research evaluation | Gate 5 exit criteria | Frozen qrels and independently judged claims, ablations, benchmark report. | [Measured and independently replayed](../experiments/GATE_6_EVALUATION.md) |

## Backlog

| Issue | User story / feature | Acceptance indicator | State |
| --- | --- | --- | --- |
| BL-01 | Ingest authorized documents | Every indexed span resolves to a manifest record, source and hash. | Verified for SciFact and fixture |
| BL-02 | Build lexical and vector indexes | Index metadata records corpus and model versions; query result IDs resolve to source text. | BM25 and MiniLM verified |
| BL-03 | Retrieve and fuse evidence | Same query/corpus/config yields comparable ranked runs for lexical, dense, hybrid and reranked strategies. | Four-way comparison |
| BL-04 | Route query type | Routing reason and rewrites are logged; original query is retained. | Route fixtures passed |
| BL-05 | Verify each claim | Contradiction and abstention are explicit; relevance alone cannot imply support. | NLI and conflict fixtures passed |
| BL-06 | Generate cited synthesis | Invalid IDs or unsupported citation mappings are rejected or marked unresolved. | Forgery tests passed |
| BL-07 | Inspect evidence | User can open the exact authorized text span and source metadata. | Source resolution tested |
| BL-08 | Export evidence dossier | Export is deterministic from the stored report and preserves provenance. | Byte-identical export tested |
| BL-09 | Evaluate retrieval | Machine-readable Recall@K/nDCG results, ranking files and latency are generated. | All four strategies on development and held-out queries |
| BL-10 | Evaluate verification | Evaluation contains support precision, recall/coverage, contradictions and failure examples. | [300 human-annotated cases](../experiments/verification-held-out.json) |

## Gate 1 review (historical)

- ER-F01 and ER-F09 passed for this scope. ER-F02 is partial until dense indexing is available. See [traceability](EVALUATION_AND_TEST_PLAN.md#requirements-traceability).
- A clean CPython 3.12.8 environment passed 33 fixture tests, lint and formatting. The independent [replay](../eval/test_scifact.py) checked all document hashes and 37,150 ranked hits. The fast checks now run in GitHub Actions.
- [Reference metadata](../experiments/scifact-bm25.json) identifies the source digest, split, configuration and measured environment. Test queries were reserved. No model training, hosting or paid calls took place.
- The starting folder lacked Git metadata. Local initialization was denied write access to `.git`. The authorized GitHub connection now commits to goatedAreeeb/EvidenceRag. Follow this roadmap's product and research gate order. The blueprint lists the last two deliverables in a different order. Both are represented in the milestone table above.

## Original Gate 1 tasks

1. Review the blueprint and PRD, resolve open hardware/data/privacy questions, and choose the smallest testable baseline.
2. Initialize local Git only if appropriate; verify repository ID, author name/email, and do not push remotely without permission.
3. Create actual build manifests/locked dependencies for the selected stack; initialize the relevant package only after choosing interfaces.
4. Implement `Corpus + BM25` and a tiny reproducible test fixture. Establish fast unit tests with mocked or authorized sample inputs.
5. Verify the gate acceptance outcome in a clean local environment; document commands and failure cases.
6. Commit actual work in coherent increments if Git identity and scope are confirmed.

## Gate review template

- Requirement IDs implemented:
- Actual files/modules changed:
- Tests run and result:
- Experiment artifact/config ID:
- Known blockers and limitations:
- One follow-up vertical slice:

## Scope control

The prior project blueprint contains optional stretch ideas. Do not start those before the relevant baseline, evaluation and failure tests run. If a proposed model does not beat or complement a simpler one, retain the honest comparison and choose a justified design.
