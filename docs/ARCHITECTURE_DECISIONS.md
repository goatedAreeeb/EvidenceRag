# EvidenceRAG — Architecture Decision Register

**Status** · Decisions for the local research prototype. The first two records retain the original Gate 1 rationale.

The [Gate 1 evidence](../experiments/GATE_1_BM25.md) covers local ingestion and retrieval. Revisit decisions when input types or evaluation conditions change.

| ID | Decision | Reason | Status |
| --- | --- | --- | --- |
| ADR-001 | Immutable corpus and span IDs | Exact provenance and test reproducibility. | Accepted |
| ADR-002 | Compare retrievers before generative models | Establish document retrieval quality from labelled qrels. | Accepted, lexical reference available |
| ADR-003 | Explicit claim verifier | Separate relevance from support/contradiction. | Accepted for local use |
| ADR-004 | Adaptive query route only after static benchmarks | Complexity must show measurable incremental value. | Accepted for local use |
| ADR-005 | Embedded exact index and same-origin viewer | Fit the measured corpus on a local CPU. | Accepted for local use |

## ADR-001 · Corpus identity and scope

ER-F01 needs stable IDs that can be resolved without trusting a caller's paths. The [dataset card](DATASET_CARD.md) describes the pinned ZIP and read-only snapshot. The SHA-256 namespace includes the corpus digest because upstream document IDs alone can collide across releases. This invalidates span IDs when a new corpus snapshot is admitted, even for unchanged documents. The [replay](../eval/test_scifact.py) verifies the mapping. Revisit for incremental updates or additional licensed collections. Retain the original snapshot descriptor for rollback.

## ADR-002 · Baseline before generation

ER-F02 and ER-F09 need comparable ranks, reproducible labels and bounded candidate sets. A CPython 3.12 in-memory inverted index fits the 5,183-document corpus on CPU. A persistent search service or neural dependency would introduce a separate setup and additional variation. The trade-off is a rebuild on each process start. Runtime dependencies are empty. uv 0.11.2 supplies the locked build and Ruff 0.15.7 supplies static checks. No providers or ports are enabled. Keep this path as a fallback and revisit persistence if corpus size or interactive startup warrants it. The [benchmark](../experiments/GATE_1_BM25.md) reports quality, resource use and failure cases.

## ADR-003 · Explicit verification

Keep retrieval scores, directional NLI scores and exact citation links separate. The deterministic builder validates each quote and displays unresolved or conflicting evidence. The [study](../experiments/GATE_6_EVALUATION.md) found substantial abstention and incorrect verdicts. Show those limits in the product and keep the viewer focused on original sources. External generation and LLM judges add unmeasured cost and are deferred.

## ADR-004 · Bounded routing

Use conservative declarative splits, explicit comparisons and at most one expansion from a matching title. The [route controls](../tests/research/test_routes.py) exercise the query forms. The measured single-claim benchmark provides little evidence of a decomposition benefit.

## ADR-005 · Embedded CPU index and static client

A 5,183 × 384 float32 matrix requires about 7.6 MiB for vector values. Exact normalized dot products fit this corpus and remove the need to manage a vector database. Revisit if scale or concurrency grows. FastAPI serves same-origin HTML, CSS and JavaScript, which keeps report cookies local and avoids a separate frontend build. The service has a single inference slot. Keep indexing and evaluation as explicit developer commands. The original stack suggestions and async administrative endpoints remain proposals.

## Alternatives to consider

- Simpler architecture before adding an additional database/broker/model.
- Deterministic/statistical baseline instead of immediately using a heavyweight model.
- Lightweight local deployment versus hosted services with additional cost and security obligations.
- Mocked or simulated resources versus production integrations.

Use [ADR_TEMPLATE.md](templates/ADR_TEMPLATE.md) for changes that materially alter data, architecture, model choice, deployment or security. Keep superseded records; do not erase decision history.
