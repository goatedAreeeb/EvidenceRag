# Frozen SciFact evaluation protocol

The [lock](../configs/study.json) records the measured source, assets, configurations, seed and membership before the first test run. The [runner](../eval/study.py) verifies it. Preview uses eight development queries and the authored diagnostic cases. No protected predictions are used for model, rule or threshold selection. Run from the project root after [setup](../docs/RESEARCH_SETUP.md) using `python -m eval.study evaluate`. The command writes to a fresh local run directory and never updates the tracked reference files.

## Decision rule

Compare hybrid with dense using the same verifier, router and 20-candidate budget. Require both lower percentile bounds for the paired differences in nDCG@10 and exact claim accuracy above zero, with hybrid answer P95 below 1,000 ms. Use 2,000 bootstrap resamples of connected groups with replacement, seed 20261227. Join queries sharing any qrel document or token multiset Dice similarity of at least 0.90. Retain equal query weights within each replicate. Report an inconclusive or negative outcome if any condition fails. All other comparisons are descriptive.

## Labels and metrics

BEIR test gives document relevance only. Verify all 300 IDs and claims against the original SciFact development annotation file. Use the human evidence sets as an independent reference for stance and rationale. No annotated rationale means insufficient within that reference. It cannot establish that the whole corpus lacks evidence. Score a citation only on an exact document, zero-based sentence and stance match. Pool unique links within each query. Sum matches, emitted links and the union of reference links across queries for micro precision and recall. Report the fraction of rationale-bearing queries with at least one whole reference set recovered.

For compound queries all clauses must agree. Any unresolved clause gives insufficient evidence. Opposed directions give conflict. Count conflict separately in the confusion matrix. Only unambiguous directional verdicts count as accepted for selective error. Null indicates a zero denominator. Failure samples are the first three query IDs in each error category. No judge model or paid generation is used.

## Comparisons and cost

- Compare BM25, MiniLM, RRF and TinyBERT at ranks 1, 5, 10 and 20. Hybrid combines two independent lists of 20. Times include prerequisites and exclude index construction.
- For lexical segmentation use 20 segment hits before deduplication by document. Compare 96-token non-overlapping windows with title and abstract sections and the original whole document.
- Compare the full hybrid answer with a four-candidate version, matched dense retrieval and a direct hybrid check that skips decomposition. Cap a second direct run at 512 lexical tokens by greedily admitting whole documents.
- Against the direct check, remove NLI and treat the first overlap-selected sentence as support. Separately force a direction on abstentions using the first selected pair or the leading sentence of the first hit. These deliberately unsafe controls run only in evaluation.
- Time synchronous application calls in method blocks on CPU. Exclude HTTP, offline scoring and index loading. Count Unicode alphanumeric tokens for search and candidate text volume. Record checked pairs and zero generative model tokens.
- The eight authored [challenge passages](../eval/challenges.json) describe two telescope-to-observatory-to-power links and two explicit negation pairs. Assess both expected documents in their respective steps at a total budget of four versus a single search, and exact positive and negative source assignment for each conflict. These transparent fixtures test behavior without estimating real-world prevalence. No new manual reviewer or model training is claimed.
