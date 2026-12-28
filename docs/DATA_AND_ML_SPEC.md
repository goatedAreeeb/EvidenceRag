# EvidenceRAG — Data and Machine Learning Specification

The [V1 study](../experiments/GATE_6_EVALUATION.md) used pretrained sentence classification. The [V2 study](../experiments/V2_RESULTS.md) fitted relevance and stance models on grouped training examples, selected a threshold separately and evaluated on an internal audit set. The optional generative review has a separate fit-only diagnostic. No generative vote contributed to the V2 audit.

## Data provenance and admissibility

BEIR SciFact corpus, queries and qrels for retrieval; inspect original SciFact rationale/verdict annotations for claim verification. Optional licensed full text has page/section/span metadata. Corpus manifests contain id, source, license, hash, text offset, split and parser version.

Reference sources (verify their current terms before downloading and before publication):

- https://github.com/beir-cellar/beir/wiki/Datasets-available
- https://github.com/allenai/scifact

Version a manifest with dataset source, license or usage restrictions, retrieval date, checksum, preprocessing version, feature schema and exact split. Keep data acquisition repeatable and document deletion/retention rules. Do not upload protected data or commit large/downloaded artifacts.

## Splits, target definition and leakage controls

Use official benchmark splits where present. Freeze held-out queries before tuning prompts or rerankers. Create a separately judged claim-level dataset for verification if qrels alone are insufficient. Avoid leakage via near-duplicate claim grouping.

Before any training or prompt tuning, define labels and units, sample grouping, exclusions, target semantics, validation/calibration/test use, and freeze a machine-readable split manifest. Use training-fitted transforms only where applicable. Check duplicates, malformed records and missing values. Record actual counts, do not invent dataset statistics.

## Model and system experiment matrix

| Candidate / baseline | Implementation and comparison |
| --- | --- |
| BM25 | Lexical baseline; retain corpus and k. |
| Dense retriever | Frozen Sentence Transformer; document model revision and normalization. |
| RRF | Combine ranked lists, tune fusion only on dev data. |
| Cross-encoder | Rerank fixed candidate pool; measure incremental latency. |
| Claim verifier | Compare BERT-small NLI with direct, routed, context-limited, overlap-only and forced-direction diagnostics. LLM-assisted verification remains optional. |

### Training and evaluation procedure

1. Run data validation and exploratory analysis; inspect representative samples and target distributions.
2. Establish the simplest reproducible baseline with fixed split/config and a documented metric implementation.
3. Add candidate models or algorithms one at a time. Keep input feature/window/candidate budgets comparable where possible.
4. Tune only on training/validation; calibration has a separate designated role. Do not use final test outputs to choose hyperparameters.
5. Record library/environment versions, seeds, code revision, model identifiers, hyperparameters, hardware and artifact hash.
6. Run held-out evaluation after design freeze, record sample counts, confidence intervals or grouped/seed variation where appropriate, and representative failure examples.
7. Keep negative results and relevant ablations; do not claim improvements unless reproduced under stated conditions.

## Required evaluation metrics

| Metric | Protocol |
| --- | --- |
| Recall@K and nDCG@K | Ranked corpus retrieval against qrels; fixed k and candidate budgets. |
| Citation precision and evidence recall | Claim-source judgement sets; exact provenance and source support. |
| Verification accuracy | Support/contradiction/insufficient classification; report class-wise metrics. |
| Selective coverage and error | Abstention precision and correctness among accepted answers. |
| Latency and token usage | P50/P95 retrieval and end-to-end latency; stage-wise overhead. |

## Result artifact schema

```yaml
experiment_id: null
project: EvidenceRAG
git_commit: null
dataset_manifest_id: null
split_id: null
config_id: null
model_or_policy_id: null
seed: null
environment: null
hardware: null
sample_count: null
metrics: {}
artifact_hashes: []
failure_examples: []
limitations: []
```

This template describes the original desired fields. The paired [retrieval](../experiments/retrieval-held-out.json) and [verification](../experiments/verification-held-out.json) records share an experiment ID. Git metadata is null when unavailable locally. The [protocol](../experiments/STUDY_PROTOCOL.md) identifies the exact files and the study report links the remote commit. Use `templates/EXPERIMENT_REPORT.md` for narrative results.
