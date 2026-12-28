# V2 internal comparison plan · 28 December 2026

This plan precedes model fitting and scoring of the audit group. The original [V1 release](https://github.com/goatedAreeeb/EvidenceRag/tree/94b4092f79e508a42db37f383ae5f29e6ef618d7) remains the reference for the completed 300-question study. Never run V2 on those questions for this comparison. Use only the admitted SciFact development set, previously used in V1 development. This is an internal audit with less independence than a new external benchmark.

1. Use the original corpus, quarantines and connected components by qrel document or multiset Dice ≥0.90. Shuffle components once with seed 20261228. The first 65% by group count are for fitting, the next 15% for choosing thresholds, and the rest for one comparison. Floor both boundaries.
2. Use the same hybrid top 20 results and unmodified single original claim in each arm, bypassing UI routing. V1 uses the released sentence rules. V2 screens at most three sentences per document in three documents. Score relevance and conditional stance using two standardized, L2-regularized binary logistic regressions. Predict support for a conditional probability ≥0.5. Score the link by multiplying relevance and predicted-side probability. Use only the focal sentence as a citation. Its preceding sentence can influence ranking but does not count as a matched link.
3. Choose one joint score threshold on calibration only from 0.05 to 0.80 in 0.025 steps. Maximize the mean of exact accuracy and micro F1 on (document, sentence, stance) links. Break ties toward the higher threshold. Retain the highest link per stance above threshold. Opposing stances yield conflict, no links yield insufficient evidence.
4. Compare exact claim accuracy and complete-rationale rate with a paired, 2,000-draw cluster bootstrap on audit. Report link precision, recall, selective error, confusion, missing denominators, latency and failures regardless of outcome. Require positive lower 95% bounds on both deltas and no precision loss to call this an internal improvement. Keep V1 available for rollback. Keep V2 opt-in until independent validation and a review of errors. No threshold changes based on audit results.
5. Candidate encoder screens are exploratory, restricted to fitting groups. No alternative, local generative model or deployment receives credit for any result from this comparison.

| Partition | Queries | Groups | SHA-256 of canonical sorted IDs |
|---|---:|---:|---|
| Fit | 487 | 294 | 2d3b22b43e2ba1bdc318b009b1d56c70a2bd7b0251e9070bfa90730b0e224e94 |
| Calibration | 106 | 68 | 6bb1bb03c2d9f9ee6e18534516775f60aa0dae8fbb2897bfddfae9670401c3f7 |
| Audit | 150 | 91 | a40947010a20e6e76d84c12f8e08f3bb833d7ab802689070fab99382d75e53a6 |
