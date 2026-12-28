# V2 evidence verification and model selection

**Decision — retain V1 as the default and offer V2 for inspection.** V2 recovers substantially more annotated rationales. The paired accuracy interval still includes zero and the verifier runs more slowly. The joint success criterion was missed. These numbers support continued study with human review.

## Internal audit

Experiment `sentence-v2` uses the [predeclared protocol](V2_PROTOCOL.md) committed on [main before fitting](https://github.com/goatedAreeeb/EvidenceRag/commit/a35a0fbf06ca0899a4d58ef5b24f708e0beabe89). The [implementation and measurements](https://github.com/goatedAreeeb/EvidenceRag/commit/04666833dd6828dab4927bb2c83ffcabe70c370d) compare single claims directly on identical hybrid top-20 hits. The evidence gate requires positive lower paired 95% bounds for accuracy and complete-rationale rate with no citation precision loss.

The [SciFact snapshot](../docs/DATASET_CARD.md) contributes 5,183 abstracts and 743 admitted development claims after 66 exclusions. Shared documents and high token overlap connect related claims into groups. Fitting uses 487 claims from 294 groups. Calibration uses 106 from 68 groups. Audit uses 150 from 91 groups. V1 had previously used development data. This limits independence. V2 neither selected models on the original 300-question split nor repeated its scoring. Compare the two columns below only within this audit.

| Measure | V1 | V2 |
|---|---:|---:|
| Correct verdicts, including correct abstentions | 64/150 (42.7%) | 75/150 (50.0%) |
| Directional answers | 9/150 | 83/150 |
| Errors among directional answers | 5/9 (55.6%) | 39/83 (47.0%) |
| Correct abstentions out of all abstentions | 60/140 | 31/53 |
| Contradictions correctly identified | 3/27 | 4/27 |
| Correct links out of all emitted links | 2/14 (14.3%) | 34/111 (30.6%) |
| Correct links out of all annotated links | 2/191 (1.0%) | 34/191 (17.8%) |
| At least one complete rationale | 2/86 (2.3%) | 33/86 (38.4%) |
| Verification P50 / P95 | 19.9 / 123.6 ms | 524.4 / 931.1 ms |

A correct link matches document, sentence index and stance. Exact text alignment can succeed even when the inference is wrong. A complete rationale means all links in at least one human evidence group were present. Extra incorrect links are possible. The timing excludes retrieval, routing and server startup. The two verifiers alternated order. Peak process working set was 909,598,720 bytes with both loaded.

- The paired accuracy change was +7.3 percentage points with a 95% cluster bootstrap interval from −4.5 to +19.0. The complete-rationale change was +36.0 points with an interval from +24.7 to +47.7 across the 57 groups with annotated evidence. Both used 2,000 resamples and seed 20261228.
- V2 recovered 40 of 59 support cases. Of the 64 claims labeled insufficient, it called 27 support, 4 contradiction and 2 conflict. V1 correctly abstained on 60. Incorrect support on IDs 1027, 1037 and 1212 and reversed contradictions on IDs 1101, 1173 and 1347 warrant review. The model often assigns a direction when the abstract only discusses the topic.
- Keep the thresholds fixed. A new independent dataset should include hard negatives, numerical changes, counterclaims, paraphrases and cases that require several sentences. The current model can only select one citation per side. No new expert judgments were collected.

## What changed

For each claim, V2 considers three hybrid papers and up to three sentences per paper with some lexical overlap. It skips suspicious text and overlength pairs. Seventeen features include coverage, character trigrams, document rank, sentence position, MiniLM similarity, direction, missing numbers and BERT entailment and contradiction scores. The preceding sentence can supply context to a second inference pass. The exact focal sentence remains the citable unit.

Two standardized, regularized logistic models estimate relevance over 4,161 training candidates and conditional stance over 343 matched candidates. We export numeric weights and the intercept for each model to [JSON](../configs/sentence-v2.json). The threshold of 0.10 maximized the specified calibration objective. It applies to the product of the two scores. Neither this score nor V1's 0.80 cutoff represents a verified probability of scientific truth. Calibration here selects a decision threshold.

The [audit record](v2-audit.json) includes code and model digests, split hashes, group counts, confusion matrices and failure IDs. The local run used CPython 3.12.8, PyTorch 2.3.1 CPU, Transformers 4.41.2, NumPy 1.26.4, four threads and an Intel Family 6 Model 183 processor. The [application environment](../requirements-app.txt) is separate. See the [historical dependency warnings](../docs/SECURITY_AND_PRIVACY.md).

## Candidate screen

The [comparison](v2-screen.json) took the first claim from each of 64 shuffled **fit groups**. Each method reordered the same ten BM25 candidates. Neural models used a 128-token limit. The small candidate pool measures reordering. It cannot establish which method retrieves the most relevant papers from the entire database. The BM25 ordering is the reference.

| Method | nDCG@5 | Recall@5 | Seconds to reorder 64 lists |
|---|---:|---:|---:|
| BM25, original order | 0.73073 | 0.80078 | 0.001 |
| MiniLM | 0.65374 | 0.75391 | 9.671 |
| TinyBERT cross-encoder | 0.61760 | 0.70703 | 1.055 |
| BGE small English v1.5 | 0.69335 | 0.80078 | 16.762 |
| E5 small v2 | 0.71182 | 0.80078 | 16.636 |
| BGE reranker base | 0.68958 | 0.75391 | 57.576 |

The times exclude BM25 candidate generation, downloads and loading. The screen re-encodes candidates for embedding models. The application instead uses a prebuilt matrix for retrieval. No tested reranker earned a default change. A full-index E5 comparison is still an open question.

For the 47 claims in those 64 with evidence, a second screen supplied the **first sorted gold sentence** to each model. BERT-small got 13/47, DeBERTa-v3-small got 19/47 and [Qwen2.5 1.5B, Q4_K_M](v2-qwen.json) got 30/47. No Qwen calls were withheld. These cases contained 37 support and 10 contradiction labels, so always choosing support gets 37/47. No insufficient cases enter this particular diagnostic. Some gold sentences belong to multi-sentence rationales. The model may reasonably abstain with incomplete context. These results give no basis for a production claim verdict from any of these models alone.

### Repeat of the Qwen diagnostic

The [instrumented replay](v2-qwen-repeat.json) on another CI runner checked the same query hash, model digest and seed. It got 26/47, including 22/37 supports and 4/10 contradictions, and abstained on 15. End-to-end review time per supplied pair was 1.40 seconds at P50 and 2.72 seconds at P95 after warm-up. Ollama reported 6,583 input and 362 output tokens in total. The original run did not capture per-class counts or timings. Both runs finished. The four-answer difference is unresolved. Temperature zero and a fixed seed did not guarantee repeatable results across these workers. No generative vote changes a stored finding.

## Repeat requests

[Local API measurements](v2-repeated.json) used one in-process ASGI client and the first claim from each of 24 fit groups. They include retrieval, routing, verification and JSON handling, excluding startup and network transport. Exact second requests used the same session and had identical response bytes in every pair. P50 / P95 were 400.5 / 730.3 ms on misses and 2.46 / 2.76 ms on hits. This is a small, sequential cache test. It says nothing about unseen-query speed, cache hit rates in use, Lambda latency or concurrent load.

## Reproduce

Use a fresh working copy with the reviewed data and pinned assets. The historical V1 study needs its [original source revision](https://github.com/goatedAreeeb/EvidenceRag/tree/94b4092f79e508a42db37f383ae5f29e6ef618d7). For the V2 audit use the research environment offline. Set `PYTHONPATH=src`, `OPENBLAS_NUM_THREADS=1`, `HF_HUB_OFFLINE=1` and `TOKENIZERS_PARALLELISM=false`. The commands below use modules from the repository root.

```sh
python -m eval.v2_features
python -m eval.v2_train
python -m eval.v2_audit
python -m eval.repeated
```

The first two commands create a development-only cache and candidate under `artifacts/`. They never overwrite the reviewed model. Compare the candidate against [the recorded weights](../configs/sentence-v2.json). Small floating-point differences are possible across machines. The audit always loads the reviewed model, writes a new directory and refuses to overwrite an existing audit. Keep individual rows offline. Never use audit errors to retune this evaluated version.

For the optional fit-only screens use the application environment, `sentencepiece==0.2.1` and the [screen workflow](../.github/workflows/screen.yml) for `python -m eval.screen`. The [local review workflow](../.github/workflows/review.yml) runs `python -m eval.review_smoke` with a loopback model. These runs use Ubuntu 24.04 x86-64 GitHub runners, reviewed snapshots and no hosted inference. The initial screens resolved model tags and recorded their digests. Subsequent runs check pinned revisions and Qwen digest.
