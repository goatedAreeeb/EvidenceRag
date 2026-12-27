# Local research environment

Run from the repository root with CPython 3.12.8. The original BM25 CLI remains usable without neural dependencies. Use an isolated environment for the full application.

```powershell
python -m venv artifacts/research
$python = '.\artifacts\research\Scripts\python.exe'
& $python -m pip install -r requirements-research.txt
$env:PYTHONPATH = 'src'
$env:OPENBLAS_NUM_THREADS = '1'
$env:TOKENIZERS_PARALLELISM = 'false'
& $python -m evidencerag fetch
& $python -m evidencerag.assets
& $python -m evidencerag.index.dense
& $python -m unittest discover -s tests/research -v
& $python eval/compare.py
```

Only the two explicit acquisition commands need internet access. They verify cached files on rerun. The [asset manifest](../data/manifests/research.json) pins each URL or Hub revision and digest. Use the [original SciFact terms](DATASET_CARD.md) for annotations. [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [MS MARCO TinyBERT](https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2) are Apache-2.0 models. The reference run used local copies of the safetensors and BERT vocabulary. The 30,522-entry vocabulary also matches [Chroma's copy](https://github.com/chroma-core/onnx-embedding/blob/430c933ad0fb3993d043fe96c11c6ee8d1ebaa11/onnx/vocab.txt). No remote model code, pickled model or hosted inference is used.

First use builds an exact cosine index in `artifacts/indexes`. Index identity includes document order, source hashes, token budgets and revisions. Startup validates file integrity and dimensions. Rebuild a damaged index by retiring its local cache directory. Each comparison writes an immutable result and text-free rankings under `artifacts/runs`. CI runs the lightweight, network-free fixture checks separately from the opt-in research suite.

## Claim verification

The [BERT-small NLI checkpoint](https://huggingface.co/Pankaj8922/bert-small-nli) is distributed under Apache-2.0. It reads a source sentence as premise and an atomic claim as hypothesis. The original SciFact corpus supplies 45,952 sentence boundaries. Matching word sequences align the original annotations to exact BEIR Unicode offsets. Inference reads the corpus only. Label files are reserved for evaluation.

The [verification policy](../configs/verification.json) bounds candidates, checks overlap and requires a winning directional probability of at least 0.80. Pairs longer than 256 wordpieces are skipped. Scores are uncalibrated. Low evidence causes abstention. When both directions qualify, both sets of quotes are retained. A citation ID binds the snapshot, claim, policy, span, offsets, quote digest, stance and score. A forged quote, changed claim or foreign span fails validation. The classifier is fallible, especially for technical negation. The interface must preserve the original text.

## Local demo

After setup run `& $python -m evidencerag.api` in the same terminal. Open http://127.0.0.1:18765 and try a claim, a comparison or two searches joined by “then”. Click a quote to highlight it and use Export JSON to save the full report. Open Benchmarks for committed development and held-out summaries when available. Stop with Ctrl+C. Choose another local port with `--port 19000` if needed. No Docker engine, database, account or paid API is required.

For a repeatable walkthrough, start with `--dataset fixture`. Enter “Sensors measured snow depth and wind above the tree line.” and open paper 103. Compare with “Quasars emit radio waves.” to see an abstention. The [browser test](../tests/browser/viewer.py) uses Chrome and Playwright 1.55.0 and starts its own fixture server on the default port.
