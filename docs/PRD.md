# EvidenceRAG — Product Requirements Document

**Status:** Gate 1 implemented. See [requirements traceability](EVALUATION_AND_TEST_PLAN.md#requirements-traceability) for current scope. Remaining requirements describe planned behavior.

## 1. Product intent

**Problem:** Research chatbots often return relevant-looking passages without proving that cited evidence actually supports a scientific claim, and can hide contradictory or insufficient evidence.

**Value proposition:** Every answer is decomposed into claims with inspectable supporting, contradicting or insufficient evidence and exact source provenance.

**Target users**

- Research student reviewing a scientific claim
- Researcher comparing evidence across studies
- ML engineer evaluating retrieval and verification configurations

**Primary user journey:** A student supplies a scientific claim. The engine retrieves abstracts using lexical and dense indexes, fuses and reranks candidates, verifies claim/paragraph pairs, identifies disagreement and returns cited evidence or abstains.

## 2. Product goals and success

- Complete the first six functional requirements as the core technical vertical slice.
- Deliver the remaining P1 requirements for the portfolio release, contingent on core gates.
- Demonstrate a reproducible baseline and at least one meaningful measured comparison or ablation.
- Produce inspectable evidence/configuration and documented failure behavior rather than black-box claims.
- Achieve a working local demo and independently rerunnable benchmark on a named machine/software environment.

The performance hypothesis is improvement over relevant matched baselines, not a promised numerical gain. Freeze quantitative targets or statistical thresholds before final evaluation and report actual results even if they do not improve.

## 3. Out of scope

- Unrestricted scraping or redistribution of protected papers
- Guaranteeing that an article itself is scientifically true
- Replacing literature review or clinical/legal professionals
- Autonomous generation of citations not in the index

## 4. Functional requirements and acceptance criteria

| ID | Requirement | User need / behavior | Acceptance criterion | Priority |
| --- | --- | --- | --- | --- |
| ER-F01 | Ingest authorized documents | Create stable document, section and span identifiers from an admissible corpus. | Every indexed span resolves to a manifest record, source and hash. | P0 |
| ER-F02 | Build lexical and vector indexes | Run repeatable BM25 and dense indexing jobs. | Index metadata records corpus and model versions; query result IDs resolve to source text. | P0 |
| ER-F03 | Retrieve and fuse evidence | Apply independent search, reciprocal rank fusion and reranking. | Same query/corpus/config yields comparable ranked runs for lexical, dense, hybrid and reranked strategies. | P0 |
| ER-F04 | Route query type | Choose lookup, claim check, comparison or bounded multi-hop retrieval. | Routing reason and rewrites are logged; original query is retained. | P0 |
| ER-F05 | Verify each claim | Classify supporting, contradicting or insufficient evidence and record confidence. | Contradiction and abstention are explicit; relevance alone cannot imply support. | P0 |
| ER-F06 | Generate cited synthesis | Produce atomic claims paired with precise evidence spans and qualifiers. | Invalid IDs or unsupported citation mappings are rejected or marked unresolved. | P0 |
| ER-F07 | Inspect evidence | Show original context, ranking scores, citations and conflict states. | User can open the exact authorized text span and source metadata. | P1 |
| ER-F08 | Export evidence dossier | Export structured answer, evidence IDs, sources, model/config and limitations. | Export is deterministic from the stored report and preserves provenance. | P1 |
| ER-F09 | Evaluate retrieval | Run fixed corpus and qrels against retrieval configurations. | Machine-readable Recall@K/nDCG results, ranking files and latency are generated. | P1 |
| ER-F10 | Evaluate verification | Use independent evidence annotations/manual review and report abstention quality. | Evaluation contains support precision, recall/coverage, contradictions and failure examples. | P1 |

## 5. Nonfunctional requirements

| ID | Requirement | Acceptance criterion |
| --- | --- | --- |
| NFR-01 | Reproducibility | A clean environment can load pinned configuration and rerun benchmark commands from documented input manifests. |
| NFR-02 | Data and model integrity | Record split/model/data/config IDs in result artifacts; deny invalid IDs and enforce holdout boundaries. |
| NFR-03 | Reliability | Validation, bounded timeouts, structured errors and predictable failure states are tested; no silent corruption. |
| NFR-04 | Security and privacy | No unlicensed document ingestion; treat passages as untrusted data, prevent retrieval prompt injection and tenant/corpus scope violations; validate citation IDs; redact private documents from logs. |
| NFR-05 | Performance transparency | Report P50/P95 latency and resource use for specified hardware/configuration; define operational limits during benchmarking. |
| NFR-06 | Usability | Dashboard exposes progress, meaningful errors, model/version and uncertainty; key workflows are keyboard-accessible and readable. |
| NFR-07 | Maintainability | Modular interfaces, typed schemas, lint/format/test configuration and clear README; CI introduced when code exists. |
| NFR-08 | Operational controls | Local demo defaults; paid providers, external infrastructure and public publication are opt-in and reviewed. |

## 6. Release criteria and product trade-offs

Core demo must prove the first vertical slice, baseline and verified test path. Portfolio release must satisfy P0/P1 acceptance or explicitly document deferred items and why. Do not trade away evaluation validity, safety boundaries or evidence provenance for UI polish. Stretch ML architectures and external integrations require measured need and separate approval where appropriate.

## 7. Open questions / decisions before implementation

- Confirm hardware availability and data acquisition permissions.
- Choose the minimum deployment infrastructure, concrete package versions and initial service ports.
- Agree on dataset subset, validation protocol, experiment budget and performance reporting thresholds.
- Confirm GitHub repository visibility, verified commit email and whether remote creation/pushing is authorized.
- Confirm what is included in a public demo; do not expose private data or credentials.
