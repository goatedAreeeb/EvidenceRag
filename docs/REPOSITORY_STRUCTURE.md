# EvidenceRAG repository map

Run commands from the checkout root. The standard-library CLI loads separately from the optional neural and API components.

| Location | Purpose |
| --- | --- |
| `src/evidencerag/ingest` | Pinned sources, bounded parsing, stable spans and membership checks |
| `src/evidencerag/index` | BM25, transformer loading and dense cache integrity |
| `src/evidencerag/retrieval/engine.py` | Candidate generation, reciprocal rank fusion and reranking |
| `src/evidencerag/routing/planner.py` | Planning, title bridge and trace |
| `src/evidencerag/verify/claims.py` | Sentence alignment, selection, NLI and citation validation |
| `src/evidencerag/generate/dossier.py` | Clause extraction and content-addressed reports |
| `src/evidencerag/api`, `web/src` | Loopback FastAPI application and same-origin evidence viewer |
| `infra/start.ps1` | Windows offline launcher and smoke checks |
| `configs`, `data/manifests` | Versioned settings, evaluation lock, source and asset checksums |
| `eval` | Baseline replay, comparison, challenge set, ablations and frozen study |
| `experiments` | Measured summaries, protocol and reports without raw SciFact text |
| `tests` | Unit, contract, integration, model, browser and independent audit checks |
| `.github/workflows` | Fast Windows/Linux checks, Linux model tests, Chrome and advisory reports |
| `docs` | Requirements, decisions, operation, evaluation and release evidence |

## Local state excluded from Git

`data/raw` stores the authorized archives. `artifacts/models` contains the verified vocabulary and weights. `artifacts/indexes` holds normalized matrices and metadata. `artifacts/runs` contains per-query results and digests. The research environment lives under `artifacts/research`. The lightweight uv environment is separate in `.venv`. Reports are held in memory unless explicitly exported.
