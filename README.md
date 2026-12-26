# EvidenceRAG

Claim-level scientific evidence retrieval and verification.

**Gate 1 is runnable locally.** Search a pinned corpus with BM25, inspect a result by span ID and reproduce a retrieval benchmark. The verifier, answer generation, HTTP API and web viewer remain planned. A high lexical score gives no verdict about a claim.

## Product

The project aims to let a reader inspect which source passages support or contradict a scientific claim, and when evidence is insufficient. The first milestone measures whether the retriever can find the right documents in the first place.

- Intended local repository: `D:\EvidenceRAG`
- Intended owner: `goatedAreeeb`
- Proposed GitHub repo: `goatedAreeeb/evidence-rag`
- Indicative scoped effort: 4–6 weeks part-time

## Run locally

Run these PowerShell commands from the project root. The tested environment used CPython 3.12.8 and uv 0.11.2. The package and tests use only the standard library at runtime. If the tools are missing, install Python 3.12.8 and use `python -m pip install -r requirements-dev.txt` in a development environment with package access.

```powershell
Set-Location D:\EvidenceRAG
$env:UV_CACHE_DIR = "artifacts/uv-cache"
$env:UV_LINK_MODE = "copy"
uv sync --offline --locked
uv run --offline --locked python -m unittest discover -s tests
uv run --offline --locked evidencerag benchmark
```

The default dataset is a six-document synthetic fixture. The benchmark writes a fresh directory under `artifacts/runs/`. Try a search and inspect its highest-ranked passage.

```powershell
$result = 'coastal rainfall' | uv run --offline --locked evidencerag search --k 2 | ConvertFrom-Json
$result.hits
uv run --offline --locked evidencerag resolve $result.hits[0].span_id
```

Search accepts a single line on stdin, up to 2,048 characters. It returns IDs and scores, or `no_matches` with an empty list. Only `resolve` prints the passage. Treat it as untrusted text. Use the same `--dataset` for both commands.

## Reproduce the SciFact baseline

Read the [dataset card](docs/DATASET_CARD.md) for attribution, split policy and retention. If the archive is absent, `fetch` explicitly contacts the official BEIR host. It verifies an existing copy offline. A manual copy of the pinned archive at `data/raw/scifact.zip` works too.

```powershell
uv run --locked evidencerag fetch
uv run --offline --locked evidencerag benchmark --dataset scifact
uv run --offline --locked python -m unittest discover -s eval -v
```

The last command builds another index, checks source hashes and ranked IDs against the saved reference, and independently recomputes metrics from upstream training judgments. The [experiment report](experiments/GATE_1_BM25.md) covers the protocol, runtime and misses.

| Development split | Documents | Queries | Recall@10 | nDCG@10 | MRR@10 | Search P50 / P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BEIR SciFact, filtered train | 5,183 | 743 | 0.7882 | 0.6660 | 0.6341 | 3.04 / 5.83 ms |

All 300 official test queries remain reserved for a later evaluation. Search latency excludes ingestion and index construction. Each search or benchmark invocation rebuilds the index in memory. The [roadmap](docs/ROADMAP_AND_BACKLOG.md) tracks the next comparison.

## Documentation index

- [`PROJECT_BLUEPRINT.md`](docs/PROJECT_BLUEPRINT.md) — Research mission, core architecture, experiments and implementation gates
- [`PRD.md`](docs/PRD.md) — Product requirements, scope, user journeys, acceptance and release scope
- [`TECHNICAL_DESIGN.md`](docs/TECHNICAL_DESIGN.md) — Architecture, component interfaces, data flow and failure semantics
- [`DATA_AND_ML_SPEC.md`](docs/DATA_AND_ML_SPEC.md) — Datasets, schemas, split discipline, modeling and experiment protocol
- [`API_CONTRACT.md`](docs/API_CONTRACT.md) — Proposed API contracts and error/validation conventions
- [`EVALUATION_AND_TEST_PLAN.md`](docs/EVALUATION_AND_TEST_PLAN.md) — Quantitative benchmark design, test strategy and traceability
- [`SECURITY_AND_PRIVACY.md`](docs/SECURITY_AND_PRIVACY.md) — Threat model, safeguards, privacy, licensing and secure development
- [`DEPLOYMENT_AND_OPERATIONS.md`](docs/DEPLOYMENT_AND_OPERATIONS.md) — Local deployment, observability, smoke tests and rollback
- [`ROADMAP_AND_BACKLOG.md`](docs/ROADMAP_AND_BACKLOG.md) — Implementation milestones, deliverables and gate criteria
- [`REPOSITORY_STRUCTURE.md`](docs/REPOSITORY_STRUCTURE.md) — Implemented and planned files
- [`ARCHITECTURE_DECISIONS.md`](docs/ARCHITECTURE_DECISIONS.md) — Accepted and proposed architecture decisions
- [`RISK_REGISTER.md`](docs/RISK_REGISTER.md) — Project-specific risks, controls and ownership
- [`RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) — Definition of done and release evidence
- [`templates/EXPERIMENT_REPORT.md`](docs/templates/EXPERIMENT_REPORT.md) — Reproducible experiment report template
- [`templates/ADR_TEMPLATE.md`](docs/templates/ADR_TEMPLATE.md) — Architecture decision record template

## Development

- Follow [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
- Run `ruff check src tests eval` and `ruff format --check src tests eval` with Ruff 0.15.7.
- Edit [configs/bm25.toml](configs/bm25.toml) for new development experiments. Restore the baseline config for the reference replay.
- Gate 1 reads no environment secrets or service settings. The API and web directories are reserved for later gates.
- Record dataset/model revisions and actual metrics; never describe unrun experiments as results.

## Attribution and license

Confirm the appropriate code license before public release. Third-party data, tools and model weights have their own terms. Keep data and models outside Git unless redistribution is explicitly allowed. See the data and security specifications.
