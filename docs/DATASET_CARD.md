# BEIR SciFact retrieval snapshot

## Origin and permitted scope

This project uses the BEIR release of SciFact for local retrieval evaluation. Wadden et al. introduced [SciFact](https://github.com/allenai/scifact) in [Fact or Fiction: Verifying Scientific Claims](https://aclanthology.org/2020.emnlp-main.609/). Thakur et al. converted it to retrieval format for [BEIR](https://openreview.net/forum?id=wCu6T5xFjeJ).

The [SciFact license](https://github.com/allenai/scifact/blob/master/LICENSE.md) lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for claims and evidence annotations and [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/) for the S2ORC abstract database. The [BeIR dataset card](https://huggingface.co/datasets/BeIR/scifact) separately labels its distribution CC BY-SA 4.0. Keep the original attribution and review applicable terms again before sharing adaptations, examples or a public demo. No redistribution of raw data is part of this repository.

The [BEIR listing](https://github.com/beir-cellar/beir/wiki/Datasets-available) supplies the archive and MD5 release identifier. On 25 December 2026 the downloaded ZIP matched `5f7d1de60b170fc8027bb7898e2efca1`. The [pinned manifest](../data/manifests/scifact.json) records the HTTPS source, review date, SHA-256 of the exact ZIP and SHA-256 of each of the four inputs. The loader verifies SHA-256 on every read. The date identifies this reference snapshot, independent of later local installations.

## Contents and exclusions

| Input | Observed records | Use |
| --- | ---: | --- |
| corpus.jsonl | 5,183 | One searchable passage per document |
| queries.jsonl | 1,109 | ID and text validation, split checks |
| qrels/train.tsv | 919 judgments for 809 IDs | Source for development |
| qrels/test.tsv | 339 judgments for 300 IDs | Used once for the [frozen study](../experiments/GATE_6_EVALUATION.md) |
| Derived development | 844 judgments for 743 IDs | Gate 1 baseline |

Each qrel associates a query with a relevant document at binary grade 1. An unjudged document gets zero gain in these metrics. Its actual relevance may be unknown. These files alone cannot resolve scientific support, contradiction, sentence rationales or the truth of a claim.

All IDs must be unique within their input, all qrel pairs must be unique and references must resolve. The two official query ID sets are disjoint. Two training queries exactly match normalized test text. For leakage control, the loader excludes every training ID whose token counts reach a Sørensen–Dice similarity of at least 0.90 to any protected query. The numerator is twice the sum of per-token minimum counts. The denominator is the two query lengths added together. This deterministic rule quarantines 66 training IDs including those two exact matches. It may exclude legitimately different claims and may miss paraphrases.

Within the development path only the split check sees held-out text. The explicit frozen study also reads the original 300 SciFact development annotations from the [verified archive](../data/manifests/research.json). The parser validates both qrel files for integrity. The development evaluator receives no test queries or test labels. The run manifest records admitted and excluded training IDs, the protected ID-set digest, file hashes and policy version. The 743 admitted IDs have 741 distinct normalized strings. Metrics give each official ID one vote. Future training or inferential statistics should group related queries and keep calibration separate.

## Passage contract

- Input text remains unchanged. The composite is `title + "\n" + text`. Offsets count Unicode code points from zero and exclude the end.
- A full-passage SHA-256 covers the UTF-8 composite. The span ID binds the corpus name, corpus file digest, parser version, document ID and content digest. Title and abstract section IDs use that span as their namespace. This is document-level provenance. Gate 3 aligns original sentence boundaries to these same offsets.
- Matching uses Unicode case folding and alphanumeric sequences, without stemming or stop-word removal. The original composite remains available through the scoped resolver.
- The [synthetic fixture](../tests/fixtures/mini) uses the same parsing contract. Its instruction-like passage is inert test data. Its scores are smoke checks only.

## Retention and recovery

Keep `data/raw/scifact.zip` and generated `artifacts/runs/` on the local machine. They are ignored by Git. BM25 lives in memory. The local vector cache persists under `artifacts/indexes`. The original annotations live in `data/raw/scifact-labels.tar.gz`. Include these and any exported JSON in the retention review. To retire a copy, remove that archive and its run directories, plus any browser download copies you retained. Keep the small reference manifests for reproducibility. If a checksum fails, inspect the local copy and restore a matching archive. Deliberate updates require a new reviewed manifest and reference run. Fetch never silently replaces an existing file.
