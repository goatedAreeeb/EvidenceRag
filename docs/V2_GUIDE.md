# EvidenceRAG V2 guide

A search engine can find a paper with the right words. A reader still has to check what the paper actually says. EvidenceRAG keeps those jobs separate.

## Try it

1. Follow the [local setup](../README.md#run-locally) and open the viewer. Choose **Check a claim** to see a full sentence. Short phrases and questions open a search without a scientific verdict.
2. Keep Hybrid and 20 papers. Submit a statement with the V1 baseline. Open a quote to read the surrounding abstract. A verdict with no citation should be treated as unresolved.
3. Switch to **V2 · Experimental** and resubmit the same claim. The ranking score is an internal selection signal. A high value cannot guarantee that the paper actually supports the claim.
4. Rate a quote as supporting, contradicting or insufficient. **Export my ratings** saves IDs and labels locally. The original **Export JSON** includes text and a trace, so keep it private. Ratings are cleared when a new report is rendered. They never enter training automatically.
5. Under **Benchmarks**, compare the paired internal audit separately from the original V1 test. Read the [failure cases](../experiments/V2_RESULTS.md) before citing performance.

## How one report is made

| Question | What happens |
|---|---|
| What should we look up? | The planner separates at most four claims or two explicit hops. A second hop may use bounded title terms from the first. |
| What papers should we open? | BM25 finds distinctive words. MiniLM compares meaning with vectors. Reciprocal rank fusion combines the two lists using ranks. |
| Which text matters? | V1 uses overlap rules and a sentence classifier. V2 learns which sentence to cite and whether it supports or contradicts a claim. It can use a preceding sentence to rank the focal one. |
| Where is the evidence? | The verifier checks the document, sentence offsets, exact quote, digest and set of allowed verdicts. Conflicting citations stay visible. |
| What can a language model do? | At the reader's request it can judge a single claim and quotation again. The graph compares its answer to the original stance. It cannot write into the dossier. |

A useful demo is a case where V1 abstains, V2 suggests a quote, and a human decides the quote is only about the topic. That exposes the difference between finding the right source and proving the claim. Avoid presenting retrieval recall as verification accuracy.

## Local model review

This feature is optional and disabled by default. It requires a trusted Ollama server listening on the same machine at `127.0.0.1:11434`. Use the application environment from the README. Installation and model download require internet access and disk space. The example uses [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) under Apache 2.0. No cloud inference is used.

```powershell
& .\artifacts\app\Scripts\python.exe -m pip install -r requirements-review.txt
ollama pull qwen2.5:1.5b
./infra/start.ps1 -ReviewModel qwen2.5:1.5b
```

On another platform use `python -m evidencerag.api --review-model qwen2.5:1.5b` with `PYTHONPATH=src`. The alternate tag `llama3.2:1b` is supported if the operator already has it installed under the [Llama 3.2 Community License](https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct). Llama has no measured score here. The UI names the tag selected by the operator. Local tag contents can change. The Qwen evaluation checks the recorded model digest.

Click **Review quote** under a citation. A session-bound lookup supplies the claim and quote. LangChain Core builds a fixed prompt. [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) routes overlong or suspect text to inspection. Eligible pairs go to [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs). The reader sees only a validated stance and whether it agrees. No tools, free-form summary, remote fallback or durable graph memory are enabled. A failed request leaves the report intact. The separate AWS handler does not run this review.

## Design choices and alternatives

| Decision | Reason and follow-up |
|---|---|
| Keep hybrid retrieval | The [original full-index study](../experiments/GATE_6_EVALUATION.md) compared hybrid and dense retrieval. [E5](https://huggingface.co/intfloat/e5-small-v2), [BGE small](https://huggingface.co/BAAI/bge-small-en-v1.5) and the [BGE reranker](https://huggingface.co/BAAI/bge-reranker-base) all trailed the BM25 ordering in a separate, limited candidate screen. Test full-index recall before replacing MiniLM. |
| Keep learned verification optional | A cheap numeric classifier is inspectable and uses existing models. [DeBERTa](https://huggingface.co/cross-encoder/nli-deberta-v3-small) beat the BERT diagnostic score but missed more than half the labels. Compare independent hard negatives and complete multi-sentence rationales before any switch. |
| Defer scientific backbones | [SciBERT](https://github.com/allenai/scibert) would require a suitable trained task head and a reviewed checkpoint. [SPECTER2](https://huggingface.co/allenai/specter2_base) uses task adapters. A paper-to-paper similarity baseline cannot establish claim-to-paper retrieval quality. Both remain unmeasured. |
| Keep exact vector search | A float32 matrix with 5,183 rows and 384 dimensions uses about 7.6 MiB. Compare [FAISS](https://github.com/facebookresearch/faiss) against exact search as the corpus grows. Consider [pgvector](https://github.com/pgvector/pgvector) for transactional metadata or [Qdrant](https://qdrant.tech/documentation/concepts/filtering/) for indexed filtering when an authorized multi-corpus use case exists. |
| Keep raw PDF uploads out of this build | The current verifier depends on known abstract boundaries. New documents need explicit ingestion rights, reliable page mapping, isolated parsing, access checks and deletion semantics before any shared search. |
| Use private Lambda for intermittent calls | The image carries a fixed CPU index. Direct invocation avoids exposing a web service. The [runbook](PRIVATE_AWS.md) covers costs, cold starts, permissions and rollback. An always-on service would require measured traffic and a separate cost review. |
