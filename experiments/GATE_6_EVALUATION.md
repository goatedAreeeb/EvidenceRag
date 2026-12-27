# Gate 6 · SciFact retrieval and evidence verification

**Measured on 27 December 2026. The joint hypothesis failed.** Hybrid retrieval improved nDCG@10 over dense search. Its claim accuracy did not improve. Of 300 claims, the hybrid pipeline assigned a single direction to just 36 and got 17 of those directions right.

[Protocol](STUDY_PROTOCOL.md) · [Frozen main commit](https://github.com/goatedAreeeb/EvidenceRag/commit/c15c0411cf6c06db6ccb9fca8aafbeec96e3f977) · [Retrieval record](retrieval-held-out.json) · [Verification record](verification-held-out.json)

## Study design

Run `compare-held-out-20261227T045709749544Z` used 5,183 abstracts and all 339 relevance judgments for the 300 BEIR test IDs. All IDs and claim texts matched original SciFact development data. Human annotations supplied 366 unique document, sentence and stance links across 188 claims. The other 112 had no annotated evidence. Unjudged alternatives can be valid. There was no additional human panel or LLM judge.

The [source lock](../configs/study.json) binds the files used in the experiment. The [dataset card](../docs/DATASET_CARD.md) explains licensing and the exclusion of 66 overlapping train IDs. The [model manifest](../data/manifests/research.json) contains revisions and file hashes. No training or test-driven threshold changes were performed. Local Git metadata was unavailable, so the records use source digests and the commit above identifies the pre-run snapshot.

The environment was Windows 11, Intel64 Family 6 Model 183, four PyTorch CPU threads, CPython 3.12.8, torch 2.3.1+cpu and Transformers 4.41.2. The full study took 137.0 s with a cached dense index and peak process working set of 1,128,865,792 bytes. Reported P50 and P95 are nearest-rank times from one sequential run. They exclude installation, loading, HTTP and dashboard rendering. Do not infer service throughput from them.

## Retrieval

| Method | Recall@10 | nDCG@10 | MRR@10 | P50 ms | P95 ms | No hit at 20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | .7876 | .6634 | .6309 | 5.26 | 10.00 | 46 |
| MiniLM | .7850 | .6443 | .6025 | 12.27 | 16.39 | 46 |
| Hybrid RRF | .8460 | .7003 | .6593 | 17.35 | 25.83 | 29 |
| Hybrid + TinyBERT | .7657 | .6107 | .5667 | 65.20 | 77.58 | 29 |

RRF combines two lists of 20 and returns 20. It recovered 21 BM25 misses and lost four prior hits. TinyBERT reordered the same documents, lowering nDCG@10 by .0897 and increasing P95 by 51.76 ms. Its pair input is capped at 128 wordpieces. This experiment cannot isolate the effect of truncation from domain mismatch. The development choice of hybrid as default and optional reranking remains unchanged.

BM25 over 10,366 separated titles and abstracts scored .6443 nDCG@10 with 12.50 ms P95. Using 14,630 fixed windows of 96 lexical tokens scored .6276 with 18.34 ms P95. Both trailed whole-document BM25. A fixed budget of 20 segments can return fewer distinct documents after deduplication.

## Verification and ablations

| Pipeline | Accuracy | Directional coverage | Error when directional | Citation precision | Evidence recall | P50 / P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hybrid, routed, 20 | .4000 | .1200 | .5278 | .2143 | .0328 | 37.58 / 153.30 |
| Dense, routed, 20 | .4067 | .0767 | .3913 | .2250 | .0246 | 28.22 / 108.98 |
| Hybrid, routed, 4 | .3967 | .1167 | .5143 | .2407 | .0355 | 40.06 / 128.14 |
| Direct hybrid, 20 | .4000 | .1200 | .5278 | .2115 | .0301 | 41.87 / 166.35 |
| Direct, 512-token context | .4167 | .1033 | .4194 | .3333 | .0328 | 36.48 / 91.30 |
| Overlap implies support, diagnostic | .5633 | .5833 | .4571 | .2514 | .1202 | 18.92 / 26.81 |
| Force a direction on abstention, diagnostic | .3433 | .9900 | .6532 | .1310 | .1120 | 58.14 / 172.74 |

The overlap heuristic beat the NLI model on overall accuracy and link recovery while missing every contradiction. It is unsuitable for scientific verification. Forcing a direction also lost accuracy. The simple majority label, support, would score 124/300 or 41.3%. The full model fell below even that baseline. Interpret verdicts as experimental suggestions and inspect the paper.

| Hybrid reference class | Count | Predicted | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Support | 124 | 14 | .6429 | .0726 | .1304 |
| Contradiction | 64 | 22 | .3636 | .1250 | .1860 |
| Insufficient | 112 | 261 | .3946 | .9196 | .5523 |

Three reports showed conflict, a class absent in the reference. Correct abstentions account for 103 of 120 correct labels. Only 12 of 56 cited links matched both the annotated sentence and stance. Just 11 of 188 evidence-bearing claims recovered a complete rationale. Exact source offsets ensure traceability. They cannot ensure a correct interpretation.

The hybrid router used 294 claim routes and six comparisons. Direct verification matched its accuracy. The [synthetic diagnostic](../eval/challenges.json) recovered both ordered two-hop paths and both opposed source pairs, with the real models. One search also found both documents on both paths. These cases do not show a general multi-hop advantage.

Hybrid averaged 13.03 query tokens and 1.75 checked sentence pairs. The retrieved lists averaged 4,784 lexical tokens for BM25, 4,502 for dense and 4,620 for both fused lists. These are text volumes before filtering and truncation. Structured synthesis used zero generative model tokens.

## Uncertainty and decision

Seed 20261227, 2,000 paired bootstrap draws and 247 connected groups yielded the following hybrid minus dense differences.

| Metric | Difference | 95% percentile interval |
| --- | ---: | ---: |
| nDCG@10 | +.0560 | +.0307 to +.0828 |
| Claim accuracy | −.0067 | −.0250 to +.0129 |

The hybrid answer P95 met the 1,000 ms limit. The accuracy interval includes zero, so the [joint rule](STUDY_PROTOCOL.md) failed. Retrieval has a measured advantage on this corpus. Verification quality remains an open research problem.

## Failure review

Among the 188 annotated claims, 177 had a rationale-bearing document in the top five of the unsplit hybrid ranking. Of these, 45 had no checked sentence in the routed report and 102 had at least one checked pair but still abstained. This points to losses after document retrieval. These descriptive counts do not isolate the verifier from candidate selection.

| Query ID | Observed failure against independent human labels |
| --- | --- |
| 1041 | The contradicting document ranked seventh, beyond the five-document verifier limit. |
| 1021 | The contradicting document ranked second, yet no sentence reached the model. |
| 100 | The supporting document ranked first. Two sentence checks ended in abstention. |
| 1270 | Sentence 8 of document 13900610 was correctly located but classified as support. The annotators marked contradiction. |
| 148 | A supporting rationale matched. A second, unannotated paper triggered a conflict. |

The examples above compare saved results to upstream human judgments, without a new human review. A future study should investigate sentence selection and scientific negation on training data, with fresh independent evaluation material. Keep this split sealed against further selection.

## Reproduce

In the [frozen checkout and environment](../docs/RESEARCH_SETUP.md#frozen-study) run the following from the repository root. Replace the last argument with the directory printed by your own run.

```powershell
& $python -m eval.study evaluate
& $python tests/research/audit_run.py artifacts/runs/compare-held-out-20261227T045709749544Z
```

The independent audit recomputed top-ten metrics and exact links from the source files. It checked 24,000 ranked links, 2,100 claim rows and 300 ID joins. Run IDs, machine timing and hashes of timed output will vary. Raw records and weights stay local.
