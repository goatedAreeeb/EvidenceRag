# EvidenceRAG — Roadmap and Implementation Backlog

**Status:** Gate 4 verified on route fixtures. Local API and product are next.

**Indicative effort:** 4–6 weeks part-time. This is an estimate for the scoped project and must be revised after hardware, data and dependency checks.

## Milestones

| Gate | Milestone | Depends on | Deliverable / exit evidence | Status |
| --- | --- | --- | --- | --- |
| Gate 1 | Corpus + BM25 | None (setup) | Manifest, parser and [official train qrels baseline](../experiments/GATE_1_BM25.md) with overlap exclusions. | Verified locally |
| Gate 2 | Dense + fusion | Gate 1 exit criteria | Embedding index, RRF, reranker and [comparison](../experiments/GATE_2_RETRIEVAL.md). | Verified on development |
| Gate 3 | Claim verifier | Gate 2 exit criteria | Exact citations, support, contradiction and abstention. | [Verification checks](../tests/research/test_verification.py) passed |
| Gate 4 | Adaptive query | Gate 3 exit criteria | Routing and bounded multi-hop experiments. | [Four route cases](../tests/research/test_routes.py) passed |
| Gate 5 | Product | Gate 4 exit criteria | Search/claim inspector, export, invalid-citation and injection tests. | Pending |
| Gate 6 | Research evaluation | Gate 5 exit criteria | Frozen qrels and independently judged claims, ablations, benchmark report. | Pending |

## Backlog

| Issue | User story / feature | Acceptance indicator | State |
| --- | --- | --- | --- |
| BL-01 | Ingest authorized documents | Every indexed span resolves to a manifest record, source and hash. | Verified for SciFact and fixture |
| BL-02 | Build lexical and vector indexes | Index metadata records corpus and model versions; query result IDs resolve to source text. | BM25 verified, vector pending |
| BL-03 | Retrieve and fuse evidence | Same query/corpus/config yields comparable ranked runs for lexical, dense, hybrid and reranked strategies. | Not started |
| BL-04 | Route query type | Routing reason and rewrites are logged; original query is retained. | Not started |
| BL-05 | Verify each claim | Contradiction and abstention are explicit; relevance alone cannot imply support. | Not started |
| BL-06 | Generate cited synthesis | Invalid IDs or unsupported citation mappings are rejected or marked unresolved. | Not started |
| BL-07 | Inspect evidence | User can open the exact authorized text span and source metadata. | Not started |
| BL-08 | Export evidence dossier | Export is deterministic from the stored report and preserves provenance. | Not started |
| BL-09 | Evaluate retrieval | Machine-readable Recall@K/nDCG results, ranking files and latency are generated. | Verified for BM25 development |
| BL-10 | Evaluate verification | Evaluation contains support precision, recall/coverage, contradictions and failure examples. | Not started |

## Gate 1 review

- ER-F01 and ER-F09 passed for this scope. ER-F02 is partial until dense indexing is available. See [traceability](EVALUATION_AND_TEST_PLAN.md#requirements-traceability).
- A clean CPython 3.12.8 environment passed 33 fixture tests, lint and formatting. The independent [replay](../eval/test_scifact.py) checked all document hashes and 37,150 ranked hits. The CI workflow is configured but has not run remotely.
- [Reference metadata](../experiments/scifact-bm25.json) identifies the source digest, split, configuration and measured environment. Test queries were reserved. No model training, hosting or paid calls took place.
- The starting folder lacked Git metadata. Local initialization was denied write access to `.git`. No commit or remote was created. Confirm the repo-local author for `goatedAreeeb` before any commit.
- Next, implement a pinned dense index on the same corpus, then fusion and reranking. Compare at matched budgets before starting verification. Follow this roadmap's product and research gate order. The blueprint lists the last two deliverables in a different order. Both remain required.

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
