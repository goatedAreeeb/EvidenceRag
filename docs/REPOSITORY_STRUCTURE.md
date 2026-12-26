# EvidenceRAG — Repository Structure

**Status:** Gate 1 source and verification paths as of 25 December 2026.

## Implemented files

The CLI runs from the checkout root. Source manifests, tests and reference results belong in version control. The raw ZIP, virtual environments and run directories stay local.

```text
EvidenceRAG/
.env.example
.github/ISSUE_TEMPLATE/feature_request.md
.github/PULL_REQUEST_TEMPLATE.md
.github/workflows/ci.yml
.gitattributes
.gitignore
.python-version
pyproject.toml
uv.lock
requirements-dev.txt
AGENTS.md
CONTRIBUTING.md
README.md
configs/bm25.toml
data/manifests/{fixture,scifact}.json
docs/DATASET_CARD.md
docs/API_CONTRACT.md
docs/ARCHITECTURE_DECISIONS.md
docs/DATA_AND_ML_SPEC.md
docs/DEPLOYMENT_AND_OPERATIONS.md
docs/EVALUATION_AND_TEST_PLAN.md
docs/PRD.md
docs/PROJECT_BLUEPRINT.md
docs/RELEASE_CHECKLIST.md
docs/REPOSITORY_STRUCTURE.md
docs/RISK_REGISTER.md
docs/ROADMAP_AND_BACKLOG.md
docs/SECURITY_AND_PRIVACY.md
docs/TECHNICAL_DESIGN.md
docs/templates/ADR_TEMPLATE.md
docs/templates/EXPERIMENT_REPORT.md
eval/test_scifact.py
experiments/GATE_1_BM25.md
experiments/scifact-bm25.json
infra/.gitkeep
src/evidencerag/{__init__,__main__,cli,core,metrics,benchmark}.py
src/evidencerag/api/.gitkeep
src/evidencerag/generate/.gitkeep
src/evidencerag/index/{__init__,bm25}.py
src/evidencerag/ingest/{__init__,manifest,sources}.py
src/evidencerag/retrieval/.gitkeep
src/evidencerag/routing/.gitkeep
src/evidencerag/verify/.gitkeep
tests/fixtures/mini/{corpus.jsonl,queries.jsonl,qrels/train.tsv,qrels/test.tsv}
tests/contract/{test_cli,test_sources}.py
tests/e2e/.gitkeep
tests/integration/test_benchmark.py
tests/unit/{test_manifest,test_retrieval}.py
web/src/.gitkeep
```

## Planned implementation file map

These filenames are proposals to create at the applicable milestone. Refine interfaces/file names as actual requirements and platform constraints become clear.

```text
src/evidencerag/ingest/chunking.py
src/evidencerag/index/dense.py
src/evidencerag/retrieval/fusion.py
src/evidencerag/retrieval/reranker.py
src/evidencerag/routing/planner.py
src/evidencerag/verify/verdict.py
src/evidencerag/generate/citations.py
src/evidencerag/api/routes.py
eval/claim_evaluation.py
eval/ablations.py
web/src/App.tsx
infra/compose.yaml (planned)
```

## Folder responsibilities

| Directory | Responsibility |
| --- | --- |
| src/evidencerag | Domain modules and public interfaces |
| docs | PRD, design, ML specification, ADRs, evaluation and operational controls |
| configs | Versioned training/benchmark/runtime configurations |
| experiments / benchmarks / eval | Reproducible experiment drivers and benchmark reports |
| data/manifests (if relevant) | Small source/split manifests only; no raw restricted data |
| models (if relevant) | Local ignored large artifacts via external paths/manifest |
| tests/unit, integration, contract, e2e | Tiered automated tests with small synthetic/admissible fixtures |
| web or dashboard | User-facing application, introduced after core pipeline |
| infra | Local deployment manifests when implemented |
| .github | Issue/PR templates; CI workflow to be implemented and validated |

Keep files cohesive, avoid giant notebooks as production logic, and do not create inert code solely to populate the tree. Introduce source files with their corresponding tests. Update this map as decisions change.
