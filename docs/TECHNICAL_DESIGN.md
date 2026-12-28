# EvidenceRAG — Technical Design

The local viewer and private inference container share a deterministic retrieval and citation path. The [V2 guide](V2_GUIDE.md) describes the additional verifier and isolated review graph. [Private AWS operations](PRIVATE_AWS.md) describes the stateless invocation contract.

## Architectural intent

Every answer is decomposed into claims with inspectable supporting, contradicting or insufficient evidence and exact source provenance.

The application uses Python 3.12, BM25, NumPy, PyTorch, Transformers, FastAPI, Pydantic and a same-origin JavaScript viewer.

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

The table above names component responsibilities. Concrete calls include the following [CLI](../README.md#reproduce-the-scifact-baseline) and service interfaces.

- `Engine.stages` runs bounded retrieval, fusion and optional reranking. `Engine.search` slices a full list.
- `plan` allocates the candidate budget. `answer` retains per-step ranks and sends each declarative claim to `Verifier.verify`.
- `synthesize` validates each finding and hashes a stable JSON body. `create_app` binds the selected dataset, engine and verifier to the [local endpoints](API_CONTRACT.md).

- `load_dataset(name) -> Dataset` verifies a known snapshot, validates both split files, and exposes scoped passages and only admitted development questions. `Dataset.resolve(span_id)` rejects missing or foreign IDs.
- `BM25(dataset, config).search(query, k) -> list[Hit]` ranks one passage per document. Each hit carries its document ID, span ID and lexical score. Zero matches return an empty list.
- `benchmark(name)` stages all local outputs and renames the run directory on success. A run contains source and split metadata in `manifest.json`, offsets and hashes in `spans.jsonl`, model metadata in `index.json`, ordered hits in `rankings.jsonl`, query metrics and durations in `measurements.jsonl`, and a summary with checksums in `result.json`. It persists no document text or raw query.

The source digest covers implementation files, the Python build manifest and lockfile. The config ID binds scoring and tokenizer versions to the parameters. A separate split ID binds the development policy and membership to the dataset manifest. Each new run receives a UTC identifier, preserving prior measurements.

## Routing and domain model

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

## Failures and observability

Startup validates corpus integrity, model digests, vocabulary, vector dimensions and index identity. The service rejects invalid references and unsafe origins before returning sensitive data. An accepted inference can produce complete, partial or abstained reports. Each claim retains a reason code. See the [contract](API_CONTRACT.md) for limits and status codes. Search returns cumulative stage times and answers expose Server-Timing. The [study](../experiments/GATE_6_EVALUATION.md) measures quality, latency and memory. Raw access logs, hosted telemetry and persistent report databases are disabled.
