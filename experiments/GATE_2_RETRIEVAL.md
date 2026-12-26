# Gate 2 · Matched retrieval comparison

Completed 26 December 2026. The [reference record](retrieval-development.json) contains the experiment ID, input and code fingerprints, SHA-256 of rankings, hardware, model revisions, parameters, timings and example misses. The checkout had no local Git metadata during measurement. [Reproduction commands](../docs/RESEARCH_SETUP.md) use CPU inference and frozen weights without sampling.

## Hypothesis and protocol

Does combining rankings recover documents absent from either single retriever? Evaluate the same 743 development queries from [Gate 1](GATE_1_BM25.md) against 5,183 documents. Each retriever returns up to 20 matches. Fusion consumes two top-20 lists and retains 20, so its total work is higher than either independent search. RRF sums 1/(60 + one-based rank). Dense retrieval uses 384-dimensional masked mean pooling, unit vectors and exact cosine search over the first 192 wordpieces including special tokens. TinyBERT scores the 20 fused candidates jointly with the query, capped at 128 wordpieces per pair. Times include the prerequisite stages, exclude startup and use a single sequential run.

| Strategy | Recall@10 | nDCG@10 | MRR@10 | P50 ms | P95 ms | No positive at 20 |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | .7882 | .6660 | .6341 | 4.10 | 7.74 | 111 |
| MiniLM | .7720 | .6444 | .6112 | 11.37 | 15.38 | 124 |
| Fusion | .8350 | .6889 | .6486 | 15.55 | 22.49 | 82 |
| Fusion + TinyBERT | .7780 | .6151 | .5744 | 56.81 | 80.89 | 82 |

## Decision and limitations

Use fusion as the default. It recovered 40 BM25 misses while losing 11 previously successful queries at 20. TinyBERT kept the same candidate pool but displaced a relevant first result on 124 queries while promoting one on only 69. Its shorter input and training domain are plausible explanations, untested here. Keep it opt-in. A held-out comparison with uncertainty follows the evaluation freeze. Relevance alone cannot establish support.
