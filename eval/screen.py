"""Small fit-only screen of rerankers and stance models. No serving downloads."""

import gc
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path
from statistics import mean

import torch
from transformers import (
    AutoModel,
    AutoModelForSequenceClassification,
    AutoTokenizer,
    BertTokenizerFast,
)

from evidencerag.assets import asset
from evidencerag.core import ValidationError, fingerprint
from evidencerag.index.bm25 import BM25, Config
from evidencerag.index.dense import encoder
from evidencerag.ingest.manifest import load_dataset
from evidencerag.metrics import score
from evidencerag.verify.claims import LABELS, Verifier

from .study import references
from .v2_split import SEED, partitions

ALLOWED = {
    "BAAI/bge-small-en-v1.5": "cls",
    "intfloat/e5-small-v2": "mean",
    "BAAI/bge-reranker-base": "cross",
    "cross-encoder/nli-deberta-v3-small": "nli",
}
ALLOWED_FILES = {
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "config.json",
    "model.safetensors",
    "vocab.txt",
    "spm.model",
    "sentencepiece.bpe.model",
}


def snapshot(repo: str) -> tuple[Path, str, str]:
    if repo not in ALLOWED:
        raise ValidationError("Unknown model")
    spec = json.loads(Path("experiments/v2-screen.json").read_bytes())[repo]
    rev = spec["revision"]
    if not re.fullmatch("[a-f0-9]{40}", rev):
        raise ValidationError("Invalid model revision")
    with urllib.request.urlopen(
        f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true", timeout=30
    ) as f:
        info = json.load(f)
    if info["sha"] != rev:
        raise ValidationError("Invalid model revision")
    folder = Path("artifacts/screen") / rev
    folder.mkdir(exist_ok=True, parents=True)
    hashes = {}
    for item in info["siblings"]:
        name = item["rfilename"]
        if name not in ALLOWED_FILES:
            continue
        if not 0 < item["size"] < 1_500_000_000:
            raise ValidationError("Invalid snapshot size")
        url = f"https://huggingface.co/{repo}/resolve/{rev}/{name}"
        digest = hashlib.sha256()
        with (
            urllib.request.urlopen(url, timeout=120) as response,
            (folder / name).open("wb") as out,
        ):
            while chunk := response.read(1024 * 1024):
                if out.tell() + len(chunk) > item["size"]:
                    raise ValidationError("Snapshot exceeded size")
                digest.update(chunk)
                out.write(chunk)
            if out.tell() != item["size"]:
                raise ValidationError("Truncated snapshot")
        hashes[name] = digest.hexdigest()
        if name == "model.safetensors" and (
            hashes[name] != item["lfs"]["sha256"] or hashes[name] != spec["sha256"]
        ):
            raise ValidationError("Weight digest mismatch")
    return folder, rev, hashes["model.safetensors"]


def embed(model, inputs, pool):
    hidden = model(**inputs).last_hidden_state
    mask = inputs.attention_mask.unsqueeze(-1)
    vectors = hidden[:, 0] if pool == "cls" else (hidden * mask).sum(1) / mask.sum(1)
    return torch.nn.functional.normalize(vectors, dim=1)


@torch.inference_mode()
def rank(model, tokenizer, mode, pool):
    values = []
    start = time.perf_counter()
    for q, hits in pool:
        texts = [p.text for p in hits]
        options = dict(padding=True, truncation=True, max_length=128, return_tensors="pt")
        if mode == "bm25":
            order = range(len(hits))
        else:
            if mode == "cross":
                inputs = tokenizer([q.text] * len(hits), texts, **options)
                scores = model(**inputs).logits[:, 0]
            else:
                prefix = (
                    "Represent this sentence for searching relevant passages: "
                    if (mode == "cls")
                    else ("query: " if mode == "mean" else "")
                )
                if mode == "mean":
                    texts = ["passage: " + t for t in texts]
                vectors = embed(model, tokenizer([prefix + q.text, *texts], **options), mode)
                scores = vectors[1:] @ vectors[0]
            if not torch.isfinite(scores).all():
                raise ValidationError("Nonfinite model scores")
            order = torch.argsort(scores, descending=True, stable=True).tolist()
        values.append(score([hits[i].document_id for i in order], q.relevant, (1, 5)))
    return {
        "n": len(values),
        "seconds": round(time.perf_counter() - start, 3),
        **{k: round(mean(r[k] for r in values), 5) for k in values[0]},
    }


@torch.inference_mode()
def oracle(model, tokenizer, labels, examples):
    start = time.perf_counter()
    correct = 0
    for premise, claim, side in examples:
        inputs = tokenizer(premise, claim, max_length=256, truncation=True, return_tensors="pt")
        logits = model(**inputs).logits[0]
        if not torch.isfinite(logits).all():
            raise ValidationError("Nonfinite logits")
        correct += int(labels[int(logits.argmax())] == side)
    return {
        "gold_sentences": len(examples),
        "correct": correct,
        "seconds": round(time.perf_counter() - start, 3),
    }


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(2)
    data = load_dataset("scifact")
    train = partitions(data)["fit"]
    qs = {q.query_id: q for q in data.development}
    cases = tuple(qs[g[0]] for g in train[:64])
    bm = BM25(data, Config.load())
    pool = [(q, [data.resolve(h.span_id) for h in bm.search(q.text, 10)]) for q in cases]
    tok = BertTokenizerFast(str(asset("vocab")), do_lower_case=True)
    base = Verifier(data, tok)
    labels = references(cases, base, True)
    docs = {p.document_id: base.sentences[p.span_id] for p in data.passages.values()}
    examples = []
    for q in cases:
        links = sorted(labels[q.query_id].links)
        if links:
            d, i, side = links[0]
            examples.append((docs[d][i].text, q.text, side))
    results = {
        "queries": fingerprint([q.query_id for q in cases]),
        "seed": SEED,
        "bm25": rank(None, None, "bm25", pool),
        "mini": rank(encoder("dense"), tok, "mini", pool),
        "tiny": rank(encoder("cross"), tok, "cross", pool),
        "bert": oracle(base.model, tok, LABELS, examples),
    }
    print("screen", json.dumps(results), flush=True)
    for name, mode in ALLOWED.items():
        try:
            path, rev, digest = snapshot(name)
            tokenizer = AutoTokenizer.from_pretrained(
                path, local_files_only=True, trust_remote_code=False
            )
            cls = AutoModelForSequenceClassification if mode in ("cross", "nli") else AutoModel
            model = cls.from_pretrained(
                path, local_files_only=True, trust_remote_code=False, use_safetensors=True
            ).eval()
            if mode == "nli":
                result = oracle(
                    model, tokenizer, ("contradiction", "support", "insufficient"), examples
                )
            else:
                result = rank(model, tokenizer, mode, pool)
            results[name] = {"revision": rev, "sha256": digest, **result}
            del model
            gc.collect()
        except Exception as error:
            results[name] = {"error": type(error).__name__, "status": getattr(error, "code", None)}
        print("screen", name, json.dumps(results[name]), flush=True)
    Path("artifacts/screen.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    if any("error" in results[k] for k in ALLOWED):
        raise SystemExit("Incomplete model screen")


if __name__ == "__main__":
    main()
