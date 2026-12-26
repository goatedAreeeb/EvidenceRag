# Gate 1 experiment · Lexical retrieval on SciFact

**Completed on 25 December 2026 for development only.** BM25 retrieved an average of 78.82% of each query's judged documents in the first ten results. It missed every judged document in the first 50 for 86 of 743 queries.

## Question and decision

Can one deterministic lexical index establish a reproducible reference for later dense and hybrid comparisons? Adopt this run as the development baseline. No other method or ablation was evaluated here. The data cannot establish an advantage over another retriever or measure claim verification.

## Reproduction record

| Field | Reference |
| --- | --- |
| Experiment | `scifact-20261225T163340877890Z-bc4bfa50e0` |
| Revision | No Git repository was available. Source SHA-256 `7a084fc201376661753cf7814fa8f43733c32fe5868986683e2c44755b86822b` |
| Dataset | [BEIR SciFact](../docs/DATASET_CARD.md), [ZIP and member checksums](../data/manifests/scifact.json) |
| Model | `bm25-positive-idf-query-tf-v1`, [k1 = 1.2, b = 0.75](../configs/bm25.toml) |
| Inputs | 5,183 title + abstract passages, 1,167,874 document tokens, 35,940 distinct terms |
| Queries | 743 filtered training IDs, 844 positive judgments, 9,392 query tokens |
| Randomness | No sampling, training, stochastic operations or seed |
| Host | Windows 11 build 26300, Intel64 Family 6 Model 183 Stepping 1, 16 logical CPUs, one CPU worker |
| Runtime | CPython 3.12.8, uv 0.11.2, standard library |
| Artifacts | [Machine-readable result](scifact-bm25.json) contains exact manifest, split, config, model and artifact digests |

From the repository root, with the pinned Python and uv versions and the verified archive installed locally, run

```powershell
uv sync --offline --locked
uv run --offline --locked evidencerag fetch
uv run --offline --locked evidencerag benchmark --dataset scifact
uv run --offline --locked python -m unittest discover -s eval -v
```

The acquisition step used a browser download of the official ZIP because the shell had no DNS access. The local `fetch` command verified the existing copy. Network success and failure paths were exercised with mocked responses. The experiment ran in a newly created virtual environment. The replay independently reads the official train TSV and checks every persisted rank against its span, original document and query ID. Timing and experiment IDs vary across runs.

## Scoring protocol

For a term occurring in df of N documents, IDF is `ln(1 + (N - df + 0.5) / (df + 0.5))`. Each matching term contributes `query_tf × IDF × tf × (k1 + 1) / (tf + k1 × (1 - b + b × length / average_length))`. Sum in lexical term order and sort by descending score, then ascending external document ID as a string. Return up to 50 matching documents. Never pad empty results.

Recall divides hits by the number of positive documents for the query. Binary nDCG uses gain 1 at a judged hit, discount `1/log2(rank + 1)` and ideal normalization at the same cutoff. MRR uses the first hit within the cutoff. Misses score zero. Report the arithmetic mean over all development IDs.

| K | Recall | nDCG | MRR |
| ---: | ---: | ---: | ---: |
| 1 | 0.5338 | 0.5585 | 0.5585 |
| 5 | 0.7213 | 0.6425 | 0.6256 |
| 10 | 0.7882 | 0.6660 | 0.6341 |
| 50 | 0.8760 | 0.6870 | 0.6385 |

## Measured resources and repeatability

The reference run spent 645.2 ms ingesting and validating the snapshot and 749.2 ms building the index. Search P50 was 3.0357 ms and P95 was 5.8327 ms across 743 sequential calls, including query tokenization, scoring and top-K selection. Percentiles use nearest rank. Pipeline time through hashing the run files was 4.024 s. Peak process working set was 117.6 MiB, including the interpreter and artifacts. A standalone CLI search pays startup, validation and indexing overhead in addition to the reported search time.

The independent replay produced the same ranking file SHA-256 and all 12 quality metrics. P50 and P95 on that run were 2.9895 ms and 5.8359 ms. The replay checked all 37,150 ranked hits. The reference describes this fixed development set. Repeated deterministic runs measure reproducibility, not sampling uncertainty. A paired comparison with grouped uncertainty estimates belongs to the later evaluation.

## Failure analysis

101 queries lacked full recall at 50. Of these, 86 missed all positives and 15 retrieved only some. The table shows the first three failures in the fixed query-ID order. Counts compare distinct normalized query terms present anywhere in each passage. No protected query text is reproduced.

| Query ID | Top document | Missing positive | Distinct query terms | Shared with top | Shared with positive |
| --- | --- | --- | ---: | ---: | ---: |
| 0 | 10608397 | 31715818 | 6 | 2 | 0 |
| 1002 | 24624992 | 13639330 | 12 | 5 | 4 |
| 1008 | 32927401 | 2547636 | 7 | 5 | 3 |

The first positive has no lexical match and cannot enter this candidate pool. The other two share vocabulary but fall below the budget. Overlap counts alone do not explain their scores because term rarity, frequency and document length also matter. A reranker limited to these 50 candidates cannot recover the missing documents. Gate 2 should measure whether an independent dense retriever recovers them under a matched budget. Preserve all negative results.
