# EvidenceRAG — Architecture Decision Register

**Status:** Gate 1 decisions accepted on 25 December 2026. Later architecture remains proposed.

The [Gate 1 evidence](../experiments/GATE_1_BM25.md) covers local ingestion and retrieval. Revisit decisions when input types or evaluation conditions change.

| ID | Decision | Reason | Status |
| --- | --- | --- | --- |
| ADR-001 | Immutable corpus and span IDs | Exact provenance and test reproducibility. | Accepted |
| ADR-002 | Compare retrievers before generative models | Establish document retrieval quality from labelled qrels. | Accepted, lexical reference available |
| ADR-003 | Explicit claim verifier | Separate relevance from support/contradiction. | Proposed |
| ADR-004 | Adaptive query route only after static benchmarks | Complexity must show measurable incremental value. | Proposed |

## ADR-001 · Corpus identity and scope

ER-F01 needs stable IDs that can be resolved without trusting a caller's paths. The [dataset card](DATASET_CARD.md) describes the pinned ZIP and read-only snapshot. The SHA-256 namespace includes the corpus digest because upstream document IDs alone can collide across releases. This invalidates span IDs when a new corpus snapshot is admitted, even for unchanged documents. The [replay](../eval/test_scifact.py) verifies the mapping. Revisit for incremental updates or additional licensed collections. Retain the original snapshot descriptor for rollback.

## ADR-002 · Baseline before generation

ER-F02 and ER-F09 need comparable ranks, reproducible labels and bounded candidate sets. A CPython 3.12 in-memory inverted index fits the 5,183-document corpus on CPU. A persistent search service or neural dependency would introduce a separate setup and additional variation. The trade-off is a rebuild on each process start. Runtime dependencies are empty. uv 0.11.2 supplies the locked build and Ruff 0.15.7 supplies static checks. No providers or ports are enabled. Keep this path as a fallback and revisit persistence if corpus size or interactive startup warrants it. The [benchmark](../experiments/GATE_1_BM25.md) reports quality, resource use and failure cases.

## Alternatives to consider

- Simpler architecture before adding an additional database/broker/model.
- Deterministic/statistical baseline instead of immediately using a heavyweight model.
- Lightweight local deployment versus hosted services with additional cost and security obligations.
- Mocked or simulated resources versus production integrations.

Use [ADR_TEMPLATE.md](templates/ADR_TEMPLATE.md) for changes that materially alter data, architecture, model choice, deployment or security. Keep superseded records; do not erase decision history.
