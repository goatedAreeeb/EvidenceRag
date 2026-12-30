# EvidenceRAG — Evaluation, Testing and Requirements Traceability

**Status** · All ten functional requirements exercised. The [preregistered study](../experiments/STUDY_PROTOCOL.md) used independent human annotations. Its [joint hypothesis failed](../experiments/GATE_6_EVALUATION.md).

## Research evaluation

Use official benchmark splits where present. Freeze held-out queries before tuning prompts or rerankers. Create a separately judged claim-level dataset for verification if qrels alone are insufficient. Avoid leakage via near-duplicate claim grouping.

**Comparison matrix**

| Baseline / candidate | Protocol |
| --- | --- |
| BM25 | Lexical baseline; retain corpus and k. |
| Dense retriever | Frozen Sentence Transformer; document model revision and normalization. |
| RRF | Combine ranked lists, tune fusion only on dev data. |
| Cross-encoder | Rerank fixed candidate pool; measure incremental latency. |
| Claim verifier | NLI against overlap and forced-direction controls. No LLM judge. |

Publish a comparison of matched configurations, data split, evaluation protocol and hardware. Report actual sample counts and group/seed variation where meaningful. Aggregate correlated samples appropriately. Perform ablations for the distinct components suggested in the project blueprint. Never interpret a later development configuration as a held-out test outcome.

| Required metric | Interpretation / method |
| --- | --- |
| Recall@K and nDCG@K | Ranked corpus retrieval against qrels; fixed k and candidate budgets. |
| Citation precision and evidence recall | Claim-source judgement sets; exact provenance and source support. |
| Verification accuracy | Support/contradiction/insufficient classification; report class-wise metrics. |
| Selective coverage and error | Abstention precision and correctness among accepted answers. |
| Latency and token usage | P50/P95 retrieval and end-to-end latency; stage-wise overhead. |

### Benchmark acceptance

- Establish baseline results and record reproducible commands.
- Compare at least one advanced design using the same data/test protocol and stated constraints.
- Save machine-readable result metadata plus charts or tables with units.
- Include at least three representative failure cases and limitations (if fewer failures exist, report actual count).
- Measure performance and resources under named hardware and config; avoid fabricated targets or misleading counterfactual latency.

## Test strategy

| Level | Purpose |
| --- | --- |
| Unit | Data transforms, scoring, policies, calibration and metric helpers |
| Contract | API request/response types and adapter boundaries with mocks |
| Integration | End-to-end core pipeline using tiny permissibly usable fixtures or synthetic data |
| End-to-end | Primary user journey, errors and visible audit/model provenance |
| Regression | Freeze deterministic fixtures/expected ranges rather than relying on unseeded model output |
| Benchmark | Real held-out data/controlled scenario run, separate from ordinary fast unit tests |
| Reliability/security | Threat cases, resource limits, malformed inputs and failure behavior |

## Mandatory project-specific tests

| Test | Pass condition |
| --- | --- |
| Out-of-corpus question | Abstain instead of presenting invented references. |
| Contradictory passages | Show conflict, preserve both evidence links and qualifications. |
| Untrusted document instruction | Content cannot override system policy or source scope. |
| Bad citation ID | Reject or mark unresolved before report is served. |
| Index rebuild | Same manifest/config preserves stable IDs and reproducible rankings where deterministic. |

## Requirements traceability

The [Gate 1 run](../experiments/GATE_1_BM25.md) covers the filtered development split. [CLI contracts](../tests/contract/test_cli.py) check that untrusted passages are inert and that an unmatched query returns no references. The tests below cover abstention, conflict and citation integrity.

| Requirement ID | Feature | Acceptance test criterion | Status |
| --- | --- | --- | --- |
| ER-F01 | Ingest authorized documents | Every indexed span resolves to a manifest record, source and hash. | Passed [unit](../tests/unit/test_manifest.py), [acquisition](../tests/contract/test_sources.py) and [SciFact replay](../eval/test_scifact.py) |
| ER-F02 | Build lexical and vector indexes | Index metadata records corpus and model versions. Result IDs resolve to source text. | [BM25](../tests/unit/test_retrieval.py) and [MiniLM](../tests/research/test_engine.py) |
| ER-F03 | Retrieve and fuse evidence | Same query/corpus/config yields comparable ranked runs for lexical, dense, hybrid and reranked strategies. | [Four strategies](../experiments/retrieval-held-out.json) |
| ER-F04 | Route query type | Routing reason and rewrites are logged; original query is retained. | [Four routes](../tests/research/test_routes.py) |
| ER-F05 | Verify each claim | Contradiction and abstention are explicit; relevance alone cannot imply support. | [NLI and conflict cases](../tests/research/test_verification.py) |
| ER-F06 | Generate cited synthesis | Invalid IDs or unsupported citation mappings are rejected or marked unresolved. | [Citation integrity](../tests/research/test_verification.py) |
| ER-F07 | Inspect evidence | User can open the exact authorized text span and source metadata. | [Chrome source inspector](../tests/browser/viewer.py) |
| ER-F08 | Export evidence dossier | Export is deterministic from the stored report and preserves provenance. | [Export identity and isolation](../tests/research/test_api.py) |
| ER-F09 | Evaluate retrieval | Machine-readable Recall@K/nDCG results, ranking files and latency are generated. | [Retrieval audit](../tests/research/audit_run.py) |
| ER-F10 | Evaluate verification | Evaluation contains support precision, recall/coverage, contradictions and failure examples. | [Held-out results](../experiments/GATE_6_EVALUATION.md), [joint verdict and rationale replay](../experiments/DECISION_AUDIT.md) and [count reconciliation](../tests/unit/test_evidence_audit.py) |

## Nonfunctional verification

| ID | Evidence and limits |
| --- | --- |
| NFR-01 | [Clean installation and CLI CI](../.github/workflows/ci.yml), [model CI](../.github/workflows/viewer.yml) and the [historical reproduction environment](RESEARCH_SETUP.md#frozen-study) |
| NFR-02 | [Manifest tests](../tests/unit/test_manifest.py), [study lock](../configs/study.json) and [independent replay](../tests/research/audit_run.py) |
| NFR-03 | [Timeout, malformed request and safe failure tests](../tests/research/test_api.py) plus acquisition tests |
| NFR-04 | [Threat controls and remaining risks](SECURITY_AND_PRIVACY.md) |
| NFR-05 | [P50, P95 and resource measurements](../experiments/GATE_6_EVALUATION.md) |
| NFR-06 | [Chrome walkthrough](../tests/browser/viewer.py) and [confusion matrix consistency](../tests/unit/test_dashboard.py) |
| NFR-07 | Ruff, unittest, Windows and Linux CI with dependencies isolated from the standard-library CLI |
| NFR-08 | [Loopback server configuration](../src/evidencerag/api/__main__.py) with no external model API or managed service |
