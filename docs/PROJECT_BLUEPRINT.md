# EvidenceRAG — Claim-Level Scientific Evidence Retrieval

**Intended project root:** `D:\EvidenceRAG`  
**GitHub owner:** `goatedAreeeb`  
**Repository** · [goatedAreeeb/EvidenceRag](https://github.com/goatedAreeeb/EvidenceRag)

This document retains the initial goals. The [roadmap](ROADMAP_AND_BACKLOG.md) sequences the viewer before the final study. Both deliverables have been tested. See [decisions](ARCHITECTURE_DECISIONS.md) and [results](../experiments/GATE_6_EVALUATION.md) for the implementation and evidence.

## Mission and scope

Build a scientific evidence engine that decomposes questions into claims, retrieves relevant source passages, determines whether evidence supports or contradicts a claim, and cites the precise source spans. It should abstain when evidence is insufficient. Unlike a generic PDF chatbot, the core contribution is the measured retrieval/verification pipeline and uncertainty-aware output.

**Research question:** Does adaptive multi-stage retrieval plus claim-level verification improve evidence retrieval and grounded answers relative to dense-only RAG at a controlled latency budget?

## Architecture

1. **Corpus:** prepare an immutable dataset manifest with IDs, hashes, source/license, document versions and split policy. Start with SciFact abstracts and optionally extend with authorized open-access papers. Parse licensed full texts into page/section/table-aware chunks with stable document and span IDs.
2. **Indexing:** build BM25 (lexical) and dense embedding indexes; retain metadata and exact evidence offsets. Compare fixed token chunks and section-aware chunks.
3. **Query engine:** identify whether a query is a direct lookup, scientific claim, comparison or multi-hop question. Rewrite/decompose only when needed. Preserve the original query and log all transformations.
4. **Retrieval pipeline:** independent lexical and dense searches, reciprocal rank fusion, cross-encoder reranking and context-budget selection. Compare the same corpus and candidate budgets across strategies.
5. **Evidence verification:** for each atomic claim, score retrieved passages for support, contradiction or insufficient evidence; a small supervised NLI-style model or calibrated verifier can complement the LLM. Use an explicit evidence schema, exact citation spans, provenance and confidence. Do not present retrieval relevance as entailment.
6. **Generation:** structured synthesis, conflicting-evidence cards and abstention. The model must not use a citation to justify facts outside its passage. Validate output schema and citation IDs. Use retrieval-only views for debugging.
7. **Product:** search UI, claim cards, linked source passages, experiment comparison dashboard and exportable evidence dossier. The app is grounded research assistance, not a system that fabricates publications or guarantees truth.

## Experiments and evaluation

- Dataset: [BEIR SciFact](https://github.com/beir-cellar/beir/wiki/Datasets-available) for retrieval qrels; inspect the original [SciFact dataset](https://github.com/allenai/scifact) and split/licensing terms for claim verification and rationale annotations. Do not conflate query-level relevance with exact citation support.
- Baselines: BM25; dense-only; hybrid via rank fusion; hybrid plus reranking; full adaptive retrieval with claim verification. Compare fixed top-K and token budgets.
- Evaluate official held-out retrieval split with Recall@K, nDCG@K, MRR where appropriate and latency. Use available evidence annotations or a separately frozen, manually judged test set for claim support, citation precision, evidence recall, contradiction identification and abstention precision/coverage.
- Construct additional multi-hop and conflicting-evidence tasks with documented annotation protocol, using only admissible text. Evaluation examples must not be used for prompt tuning or fine-tuning.
- Measure faithfulness with human spot checks and calibrate any LLM-as-judge against human annotations; report the judge's limitations and disagreement. Include retrieval/generation token usage and P50/P95 latency.
- Ablate segmentation, query decomposition, rank fusion, reranking, verifier and abstention. Report quality-versus-latency curves and representative failure examples.

## Build gates

| Gate | Deliverable / acceptance criteria |
|---|---|
| 1 | Immutable SciFact corpus and qrels, dataset card, reproducible lexical retrieval benchmark. |
| 2 | Dense index + rank fusion + cross-encoder reranker; comparison script and saved result metadata. |
| 3 | Claim extraction and verification, exact span/source citations, contradictory and insufficient-evidence states. |
| 4 | Query routing and multi-hop retrieval with bounded retrieval budget; evaluate each route. |
| 5 | Held-out retrieval and manually judged answer benchmarks, ablations and prompt-injection/invalid-citation tests. |
| 6 | Deploy local API and evidence viewer, including reproducible benchmark commands and failure report. |

**Stretch:** contrastive fine-tuning of an embedding model or cross-encoder using authorized training data and hard negatives. Evaluate against a frozen baseline and test corpus; publish no restricted dataset content or model weights contrary to licensing. Only pursue fine-tuning if the baseline and dataset split are sound.

## Suggested stack and repository

Python, Sentence Transformers, Hugging Face Transformers, PyTorch, BM25, one vector store (Qdrant or pgvector), FastAPI, Pydantic, React/TypeScript; optional RAGAS for supplementary evaluation, not a substitute for labelled qrels or manual checking. Structure: `src/ingest/`, `src/index/`, `src/retrieval/`, `src/verify/`, `src/generate/`, `api/`, `web/`, `eval/`, `tests/`, `docs/`, `.github/workflows/`.

Keep corpus download scripts and manifest rather than committing bulky data. Pin model revisions and dependencies, record modality/corpus/version and benchmark split. Use GitHub account `goatedAreeeb` and its verified commit email/noreply address through repo-local config. No fake performance claims, backdated commits, private paper uploads, or unapproved pushes.

**Definition of done:** independently replayable retrieval evaluation, claim-level support verification with exact provenance and failure/abstention handling, a benchmarked product, and a documented study of which components actually helped.

**Indicative effort:** 4–6 weeks part-time.
