# EvidenceRAG — Evaluation, Testing and Requirements Traceability

**Status:** Gate 1 verified locally on 25 December 2026. Later benchmarks and product tests remain planned.

## Research evaluation

Use official benchmark splits where present. Freeze held-out queries before tuning prompts or rerankers. Create a separately judged claim-level dataset for verification if qrels alone are insufficient. Avoid leakage via near-duplicate claim grouping.

**Comparison matrix**

| Baseline / candidate | Protocol |
| --- | --- |
| BM25 | Lexical baseline; retain corpus and k. |
| Dense retriever | Frozen Sentence Transformer; document model revision and normalization. |
| RRF | Combine ranked lists, tune fusion only on dev data. |
| Cross-encoder | Rerank fixed candidate pool; measure incremental latency. |
| Claim verifier | Compare evidence classification/NLI style baseline and calibrated LLM-assisted verifier; only fine-tune using admissible training labels. |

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

The [Gate 1 run](../experiments/GATE_1_BM25.md) covers the filtered development split. [CLI contracts](../tests/contract/test_cli.py) check that untrusted passages are inert and that an unmatched query returns no references. Generation abstention, contradiction handling and citation validation remain separate acceptance tests for later gates.

| Requirement ID | Feature | Acceptance test criterion | Status |
| --- | --- | --- | --- |
| ER-F01 | Ingest authorized documents | Every indexed span resolves to a manifest record, source and hash. | Passed [unit](../tests/unit/test_manifest.py), [acquisition](../tests/contract/test_sources.py) and [SciFact replay](../eval/test_scifact.py) |
| ER-F02 | Build lexical and vector indexes | Index metadata records corpus and model versions. Result IDs resolve to source text. | [BM25 rebuild passed](../tests/unit/test_retrieval.py). Dense pending |
| ER-F03 | Retrieve and fuse evidence | Acceptance: Same query/corpus/config yields comparable ranked runs for lexical, dense, hybrid and reranked strategies. | Pending |
| ER-F04 | Route query type | Acceptance: Routing reason and rewrites are logged; original query is retained. | Pending |
| ER-F05 | Verify each claim | Acceptance: Contradiction and abstention are explicit; relevance alone cannot imply support. | Pending |
| ER-F06 | Generate cited synthesis | Acceptance: Invalid IDs or unsupported citation mappings are rejected or marked unresolved. | Pending |
| ER-F07 | Inspect evidence | Acceptance: User can open the exact authorized text span and source metadata. | Pending |
| ER-F08 | Export evidence dossier | Acceptance: Export is deterministic from the stored report and preserves provenance. | Pending |
| ER-F09 | Evaluate retrieval | Machine-readable Recall@K/nDCG results, ranking files and latency are generated. | Passed [integration](../tests/integration/test_benchmark.py) and [SciFact replay](../eval/test_scifact.py) for lexical development |
| ER-F10 | Evaluate verification | Acceptance: Evaluation contains support precision, recall/coverage, contradictions and failure examples. | Pending |

## Nonfunctional verification

- NFR-01: reproduce a benchmark on a clean environment with exact config/data references.
- NFR-02: test invalid IDs, held-out split boundaries and version metadata.
- NFR-03: exercise timeouts, malformed inputs and dependency failures.
- NFR-04: run the security checklist and project-specific threat tests.
- NFR-05: record stage latency and resource use in named conditions.
- NFR-06: walkthrough of primary UI journey including keyboard navigation and error state.
- NFR-07: run formatting/lint/test tooling and inspect modular interfaces.
- NFR-08: confirm paid/external operations are disabled in defaults.
