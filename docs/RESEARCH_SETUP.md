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
