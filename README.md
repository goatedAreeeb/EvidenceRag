# EvidenceRAG

[![Offline retrieval checks](https://github.com/goatedAreeeb/EvidenceRag/actions/workflows/ci.yml/badge.svg)](https://github.com/goatedAreeeb/EvidenceRag/actions/workflows/ci.yml)
[![Local evidence viewer](https://github.com/goatedAreeeb/EvidenceRag/actions/workflows/viewer.yml/badge.svg)](https://github.com/goatedAreeeb/EvidenceRag/actions/workflows/viewer.yml)

EvidenceRAG searches 5,183 scientific abstracts and shows the exact sentences behind a model's suggested verdict. Open the source in context, compare conflicting findings and export the citations, search steps and model revisions as JSON.

**How often did it get both the answer and the evidence right?** In a 150-claim internal comparison, V2 gave 83 support or contradiction answers. Just **23** matched the human verdict and contained a complete annotated rationale. Another 21 matched the label alone. The remaining 39 were wrong. Use it to inspect sources and check each interpretation.

[Evidence audit](experiments/DECISION_AUDIT.md) · [Engineering review and priorities](docs/PORTFOLIO_REVIEW.md) · [Live local setup](#run-locally)

## Explore the recorded results offline

From a checkout with Python 3.12, run the following in PowerShell. No additional packages, weights, data downloads or server are required.

```powershell
$env:PYTHONPATH = 'src'
python -m eval.preview
Invoke-Item .\artifacts\EvidenceRAG.html
```

On macOS or Linux run `PYTHONPATH=src python -m eval.preview` and open the printed path. Switch between V1 and V2 to compare answer quality and abstentions. The separate 300-claim study covers V1 only. The offline file displays measured results. Use the [local viewer](#run-locally) to submit a new claim.

## V2 release candidate

Select **V2 · Experimental** in the SciFact viewer to compare the trained verifier with V1. V2 recovered a complete rationale in 33 of 86 evidence-bearing cases, up from 2. Ten of those 33 V2 reports also cited the opposite stance and returned conflict. The overall accuracy difference was inconclusive. V1 remains the default. The [experiment report](experiments/V2_RESULTS.md) includes uncertainty, class errors, timings, alternative models and both Qwen runs.

- [Local second reading](docs/V2_GUIDE.md) uses Ollama to flag disagreement without editing the original report. No hosted AI key is required.
- [Private AWS inference](docs/PRIVATE_AWS.md) runs both policies through IAM-authenticated Lambda invocation. [Five warm checks passed](experiments/PRIVATE_INFERENCE.md) after two startup timeouts. The viewer remains on loopback.
- The [original V1 study](experiments/GATE_6_EVALUATION.md) measured 84.6% document Recall@10 on 300 claims, 120 correct verdicts and 261 abstentions. Only 17 of 36 directional answers were right. These 300 questions are outside the V2 comparison.

[Study and failure analysis](experiments/GATE_6_EVALUATION.md) · [Setup](docs/RESEARCH_SETUP.md) · [API](docs/API_CONTRACT.md) · [Release checklist](docs/RELEASE_CHECKLIST.md) · [Browser checks and screenshots](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52634043397)

## Run locally

Use CPython 3.12.8 at the repository root. If the application environment, weights and data are already installed on Windows, run `./infra/start.ps1` and open [the local viewer](http://127.0.0.1:18765). The server listens only on loopback. No Docker, external database, API key or hosted inference is needed.

For a new checkout, review the [dataset terms](docs/DATASET_CARD.md) and [research dependency notes](docs/SECURITY_AND_PRIVACY.md) first. Run these PowerShell commands in order. Only installation and the two explicit acquisition steps require a network connection.

```powershell
python -m venv artifacts/app
$python = '.\artifacts\app\Scripts\python.exe'
& $python -m pip install -r requirements-app.txt
$env:PYTHONPATH = 'src'
$env:OPENBLAS_NUM_THREADS = '1'
$env:TOKENIZERS_PARALLELISM = 'false'
& $python -m evidencerag fetch
& $python -m evidencerag.assets
& $python -m evidencerag.index.dense
& $python -m evidencerag.api
```

On Linux use `artifacts/app/bin/python` and export the same environment variables. [CI](.github/workflows/viewer.yml) installs the CPU build of torch first. Startup verifies checksums. Keep the terminal open and use Ctrl+C to stop. To change the port pass `--port 19000`.

### Walkthrough

1. Start `./infra/start.ps1 -Dataset fixture` for the reproducible six-document demo. Alternatively append `--dataset fixture` to the Python server command.
2. Enter **Sensors measured snow depth and wind above the tree line.** Open the citation to see its exact source in paper 103. Expand the trace and export the report.
3. Enter **Quasars emit radio waves.** Expect insufficient evidence. Try **coastal rainfall versus forest canopy** or **mountain snow then wind depth** to explore two searches.
4. Restart with SciFact for the full corpus and Benchmarks tab. Use only non-sensitive input. Reports remain in process memory until eviction or shutdown. Exports include the submitted text.

## Architecture

A manifest binds document IDs to title and abstract hashes. An in-memory BM25 index and a cached 384-dimensional MiniLM matrix search the same corpus. Reciprocal rank fusion combines their ranks. A TinyBERT reranker is optional. The planner limits multi-hop requests to two steps. The NLI model checks original sentences for agreement and contradiction. A deterministic report builder validates citation identity and exact offsets before serving the dossier through FastAPI and a plain JavaScript viewer.

## Held-out results

| Method | Recall@10 | nDCG@10 | MRR@10 | P95 search ms |
| --- | ---: | ---: | ---: | ---: |
| BM25 | .7876 | .6634 | .6309 | 10.00 |
| MiniLM | .7850 | .6443 | .6025 | 16.39 |
| Hybrid | .8460 | .7003 | .6593 | 25.83 |
| Hybrid + reranker | .7657 | .6107 | .5667 | 77.58 |

On one Windows CPU run, hybrid improved nDCG@10 by .0560 over dense search. The 95% grouped bootstrap interval was .0307 to .0828. Hybrid claim accuracy was 40.0% versus 40.7% for dense. The joint improvement criterion failed. Exact citation precision was 12/56 and evidence recall was 12/366. See the [frozen protocol](experiments/STUDY_PROTOCOL.md), [retrieval data](experiments/retrieval-held-out.json) and [verification data](experiments/verification-held-out.json).

## Verify and reproduce

Stop the server with Ctrl+C before running these in the same shell. Start new experiments on development data.

```powershell
& $python -m unittest discover -s tests
& $python -m unittest discover -s tests/research -v
& $python -m unittest discover -s tests/research -p full_demo.py
& $python -m unittest discover -s eval
& $python eval/compare.py
```

The frozen study requires its original source revision. [Reproduction instructions](docs/RESEARCH_SETUP.md#frozen-study) explain how to run and audit it separately. The application uses updated dependencies and is tested on synthetic examples. Its outputs can vary from those measured on the historical environment. The [study report](experiments/GATE_6_EVALUATION.md) documents the audit, bootstrap, ablations and limitations. Browser CI runs real models, tests synthetic examples at desktop and mobile widths, and checks the full SciFact dashboard. Screenshots contain synthetic data or aggregate metrics only.

## Reproduce the SciFact baseline

For a small offline test, CPython 3.12, the repository and the standard library suffice. The lexical CLI defaults to the synthetic fixture. Use the full dataset after `fetch`.

```powershell
$env:PYTHONPATH = 'src'
python -m evidencerag benchmark
$result = 'coastal rainfall' | python -m evidencerag search --k 2 | ConvertFrom-Json
python -m evidencerag resolve $result.hits[0].span_id
python -m evidencerag benchmark --dataset scifact
```

The [lexical baseline](experiments/GATE_1_BM25.md) and [model comparison](experiments/GATE_2_RETRIEVAL.md) use 743 admitted development queries. The protected study is distinct. [Development tools](requirements-dev.txt) provide uv and Ruff for the locked baseline and code checks.

## Documentation index

- [`PROJECT_BLUEPRINT.md`](docs/PROJECT_BLUEPRINT.md) — Research mission, core architecture, experiments and implementation gates
- [`PRD.md`](docs/PRD.md) — Product requirements, scope, user journeys, acceptance and release scope
- [`TECHNICAL_DESIGN.md`](docs/TECHNICAL_DESIGN.md) — Architecture, component interfaces, data flow and failure semantics
- [`DATA_AND_ML_SPEC.md`](docs/DATA_AND_ML_SPEC.md) — Datasets, schemas, split discipline, modeling and experiment protocol
- [`API_CONTRACT.md`](docs/API_CONTRACT.md) — Local API contracts and error/validation conventions
- [`EVALUATION_AND_TEST_PLAN.md`](docs/EVALUATION_AND_TEST_PLAN.md) — Quantitative benchmark design, test strategy and traceability
- [`SECURITY_AND_PRIVACY.md`](docs/SECURITY_AND_PRIVACY.md) — Threat model, safeguards, privacy, licensing and secure development
- [`DEPLOYMENT_AND_OPERATIONS.md`](docs/DEPLOYMENT_AND_OPERATIONS.md) — Local deployment, observability, smoke tests and rollback
- [`ROADMAP_AND_BACKLOG.md`](docs/ROADMAP_AND_BACKLOG.md) — Implementation milestones, deliverables and gate criteria
- [`REPOSITORY_STRUCTURE.md`](docs/REPOSITORY_STRUCTURE.md) — Module and artifact locations
- [`ARCHITECTURE_DECISIONS.md`](docs/ARCHITECTURE_DECISIONS.md) — Accepted and proposed architecture decisions
- [`RISK_REGISTER.md`](docs/RISK_REGISTER.md) — Project-specific risks, controls and ownership
- [`RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) — Definition of done and release evidence
- [`templates/EXPERIMENT_REPORT.md`](docs/templates/EXPERIMENT_REPORT.md) — Reproducible experiment report template
- [`templates/ADR_TEMPLATE.md`](docs/templates/ADR_TEMPLATE.md) — Architecture decision record template

## Development

- Follow [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
- Run `ruff check src tests eval` and `ruff format --check src tests eval` with Ruff 0.15.7.
- Edit [configs/bm25.toml](configs/bm25.toml) for new development experiments. Restore the baseline config for the reference replay.
- Keep downloaded files and generated run directories outside version control.
- Record dataset/model revisions and actual metrics. Never describe unrun experiments as results.

## Attribution and license

The repository grants no additional code license. A permissive license requires the owner's choice. Third-party data, tools and model weights have their own terms. Keep data and models outside Git unless redistribution is explicitly allowed. See the data and security specifications.
