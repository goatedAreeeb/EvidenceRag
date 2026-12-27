# EvidenceRAG — Technical Design

**Status:** Gate 1 implemented as a local CLI. The end-to-end architecture below remains the target.

## Architectural intent

Every answer is decomposed into claims with inspectable supporting, contradicting or insufficient evidence and exact source provenance.

**Proposed stack:** Python, Sentence Transformers, Hugging Face Transformers, PyTorch, BM25, Qdrant or pgvector (choose one), FastAPI, Pydantic, React/TypeScript; optional RAGAS.

### End-to-end flow

Authorized corpus → parse/segment/manifest → BM25 + dense indexes → query route/decompose → independent retrieval → RRF → cross-encoder → claim verifier → grounded synthesis or abstention → citation inspector.

### Deployment boundary

Local API, one vector store and web interface; indexes built as explicit jobs. Run search and evidence-linked answer smoke tests using a small permitted sample corpus. Keep data and indexes outside Git.

## Component responsibilities and contracts

| Component | Responsibility | Interface / behavior | State and constraints |
| --- | --- | --- | --- |
| ingest | Parse authorized input, segment and register provenance | ingest_document() -> manifest | versioned corpus and source metadata |
| index | Build lexical and dense indexes with stable IDs | build_index(corpus_version) | model revision and chunk config |
| retrieval | Lexical/dense/fusion/rerank under budget | retrieve(query,config) -> passages | ordered IDs, scores, latency |
| routing | Query type and bounded decomposition | plan_query(query) -> retrieval_plan | original and rewritten queries |
| verification | Claim-to-span support/contradiction checks | verify(claim,passages) -> verdict | confidence, evidence IDs, abstention |
| generation | Structured evidence dossier and citation validation | synthesize(claims,evidence) -> report | reject invalid references; preserve conflicting findings |
| eval | Run qrels, judgement sets and ablations | evaluate(config,split) -> metrics | frozen test set and manifests |
| web | Evidence explorer, experiment comparison, exports | read source/report APIs | show evidence scope and uncertainty |

### Implemented local contracts

The table above describes the proposed application. Gate 1 exposes these Python interfaces and the [CLI](../README.md#run-locally).

- `load_dataset(name) -> Dataset` verifies a known snapshot, validates both split files, and exposes scoped passages and only admitted development questions. `Dataset.resolve(span_id)` rejects missing or foreign IDs.
- `BM25(dataset, config).search(query, k) -> list[Hit]` ranks one passage per document. Each hit carries its document ID, span ID and lexical score. Zero matches return an empty list.
- `benchmark(name)` stages all local outputs and renames the run directory on success. A run contains source and split metadata in `manifest.json`, offsets and hashes in `spans.jsonl`, model metadata in `index.json`, ordered hits in `rankings.jsonl`, query metrics and durations in `measurements.jsonl`, and a summary with checksums in `result.json`. It persists no document text or raw query.

The source digest covers implementation files, the Python build manifest and lockfile. The config ID binds scoring and tokenizer versions to the parameters. A separate split ID binds the development policy and membership to the dataset manifest. Each new run receives a UTC identifier, preserving prior measurements.

## Persistent domain model

Gate 4 routes short phrases and questions to retrieval-only lookup. Declarative statements go to the verifier. Independent clauses and explicit “versus” comparisons share the candidate budget. “Then” or an arrow requests two hops. The second search can include up to three tokenized terms from a matching first title. The trace retains the original claim and the bridge source. Only the original claim is verified. The 4–20 budget counts retained candidates across steps. Each hybrid step independently requests that step's allowance from both indexes. No passage is executable. The [route suite](../tests/research/test_routes.py) checks each route for a top-three expected source on the synthetic fixture, checks budget exhaustion and rejects additional hops. It cannot establish general multi-hop accuracy.

- Corpus(id, manifest_version, license_summary, created_at)
- Document(id, corpus_id, source_uri, source_version, content_hash)
- Span(id, document_id, section, start_offset, end_offset, text_hash)
- RetrievalRun(id, query_id, config, ranked_span_ids, latency_ms)
- Claim(id, report_id, text, verdict, confidence, evidence_span_ids)
- Report(id, corpus_version, query, claims, status, citations)

### Storage and lifecycle

- Metadata records carry stable identifiers, timestamps where relevant, data/model/config versions and input/output provenance.
- Keep bulky data, indices, weights and large outputs in a local artifact location outside Git. Store references and checksums instead of embedding large binaries in metadata.
- Define foreign-key/ownership constraints and migration strategy if a relational DB is adopted. Avoid premature distributed infrastructure.
- Explicitly validate user-provided IDs, input sizes, schemas and access scopes; never construct arbitrary filesystem paths from user strings.

## Error handling and state transitions

- Job-like operations: queued → running → succeeded / failed / cancelled. An incomplete result is not silently reported as success.
- Prediction/report-like operations: accepted → validated → complete or rejected/partial/abstained. Preserve reason codes and evidence/model versions.
- For side-effectful operations, define an idempotency key and record prior state; only retry known safe operations with a bounded policy.
- Classify input errors, authorization errors, service unavailability, resource/budget exhaustion and internal errors. Return safe client errors; store sanitized internal diagnostics with request/run ID.

## Observability

Track request/run latency by stage; counters for success, validation failure, timeouts and degraded state; model/data/config IDs; and domain-specific benchmarks defined in the evaluation plan. Do not log protected inputs by default. Instrument local demo first and avoid collecting telemetry that is not needed.

## Architecture decisions

| Proposed decision | Reason |
| --- | --- |
| Immutable corpus and span IDs | Exact provenance and test reproducibility. |
| Compare retrievers before generative models | Ground retrieval performance in labelled qrels rather than subjective chatbot quality. |
| Explicit claim verifier | Separate relevance from support/contradiction. |
| Adaptive query route only after static benchmarks | Complexity must show measurable incremental value. |

## Implementation contract

Review choices against actual hardware, dataset and developer environment, then confirm exact dependencies and interfaces in an ADR. Version request/response schemas and keep adapter tests deterministic. Add worker queues only where actual asynchronous workloads require them. Reference [API_CONTRACT.md](API_CONTRACT.md) and [DATA_AND_ML_SPEC.md](DATA_AND_ML_SPEC.md).
