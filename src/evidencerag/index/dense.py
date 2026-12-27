"""CPU-only exact vector search over normalized MiniLM embeddings."""

import json
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import load_file
from transformers import BertConfig, BertForSequenceClassification, BertModel, BertTokenizerFast

from ..assets import ASSETS, asset, check
from ..core import ValidationError, encode, fingerprint, query_tokens, sha256
from ..ingest.manifest import Dataset
from .bm25 import Hit


@dataclass(frozen=True)
class Settings:
    version: str
    dense_tokens: int
    pair_tokens: int
    query_tokens: int
    batch_size: int
    threads: int
    rrf_constant: int
    budget: int
    cutoffs: tuple[int, ...]
    cpu: bool

    def __post_init__(self) -> None:
        if not (
            self.cpu is True
            and 4 <= self.query_tokens < self.pair_tokens - 4
            and self.pair_tokens <= 512
            and 16 <= self.dense_tokens <= 512
            and 1 <= self.batch_size <= 64
            and 1 <= self.threads <= 16
            and 1 <= self.rrf_constant <= 1000
            and self.cutoffs
            and tuple(sorted(set(self.cutoffs))) == self.cutoffs
            and 1 <= self.cutoffs[0] <= self.cutoffs[-1] == self.budget <= 50
        ):
            raise ValidationError("Invalid retrieval budgets.")

    @classmethod
    def load(cls) -> "Settings":
        try:
            values = json.loads(Path("configs/retrieval.json").read_bytes())
            values["cutoffs"] = tuple(values["cutoffs"])
            return cls(**values)
        except (ValueError, KeyError, TypeError) as exc:
            raise ValidationError("Malformed retrieval settings.") from exc

    @property
    def identity(self) -> str:
        retrieval_assets = {k: ASSETS[k] for k in ("dense", "cross", "annotations", "vocab")}
        return fingerprint([asdict(self), retrieval_assets, "mean-pool-cosine-v1"])


def encoder(kind: str) -> BertModel | BertForSequenceClassification:
    """Instantiate only known BERT classes. Never run Hub code or deserialize pickle."""
    width, heads, layers, cls = {
        "dense": (384, 12, 6, BertModel),
        "cross": (128, 2, 2, BertForSequenceClassification),
        "nli": (512, 8, 4, BertForSequenceClassification),
    }[kind]
    config = BertConfig(
        hidden_size=width,
        num_hidden_layers=layers,
        num_attention_heads=heads,
        intermediate_size=4 * width,
        num_labels=3 if kind == "nli" else 1,
    )
    model = cls(config)
    state = load_file(str(asset(kind)))
    if kind == "nli":
        state = {
            k.replace("LayerNorm.gamma", "LayerNorm.weight").replace(
                "LayerNorm.beta", "LayerNorm.bias"
            ): v
            for k, v in state.items()
        }
    # Legacy transformers saved this constant buffer. Current BERT constructs it internally.
    key = ("bert." if kind == "cross" else "") + "embeddings.position_ids"
    if key in state and not torch.equal(state.pop(key), torch.arange(512).unsqueeze(0)):
        raise ValidationError("Unexpected BERT positional indices.")
    model.load_state_dict(state, strict=True)
    return model.eval()


class Dense:
    def __init__(self, dataset: Dataset, settings: Settings):
        self.settings = settings
        self.docs = tuple(dataset.passages.values())
        self.manifest_id = dataset.manifest_id
        torch.set_num_threads(settings.threads)
        # The first positional argument is the BERT vocabulary in Transformers 4 and 5.
        self.tokenizer = BertTokenizerFast(str(asset("vocab")), do_lower_case=True)
        if len(self.tokenizer) != 30522 or self.tokenizer.encode("the") != [101, 1996, 102]:
            raise ValidationError("Incompatible BERT tokenizer.")
        self.model = encoder("dense")
        self.index_id = fingerprint(
            [dataset.manifest_id, settings.identity, [p.span_id for p in self.docs]]
        )
        self.matrix = self._open()
        self.matrix.flags.writeable = False

    @torch.inference_mode()
    def embed(self, texts: list[str]) -> np.ndarray:
        inputs = self.tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=self.settings.dense_tokens,
            return_tensors="pt",
        )
        hidden = self.model(**inputs).last_hidden_state
        mask = inputs.attention_mask.unsqueeze(-1)
        mean = (hidden * mask).sum(dim=1) / mask.sum(dim=1)
        return torch.nn.functional.normalize(mean, dim=1).numpy()

    def _open(self) -> np.ndarray:
        root = Path("artifacts/indexes")
        folder = root / self.index_id
        if not folder.resolve().is_relative_to(Path.cwd()):
            raise ValidationError("Invalid cache path.")
        root.mkdir(parents=True, exist_ok=True)
        if not folder.exists():
            with tempfile.TemporaryDirectory(dir=root) as temp:
                stage = Path(temp) / "index"
                stage.mkdir()
                matrix = np.empty((len(self.docs), 384), dtype=np.float32)
                size = self.settings.batch_size
                for i in range(0, len(self.docs), size):
                    matrix[i : i + size] = self.embed([p.text for p in self.docs[i : i + size]])
                    if i % (size * 32) == 0:
                        print(
                            f"Encoded {min(i + size, len(self.docs))}/{len(self.docs)}", flush=True
                        )
                path = stage / "vectors.npy"
                np.save(path, matrix, allow_pickle=False)
                (stage / "metadata.json").write_bytes(
                    encode(
                        {
                            "manifest": self.manifest_id,
                            "index": self.index_id,
                            "config": asdict(self.settings),
                            "model": ASSETS["dense"],
                            "sha256": sha256(path.read_bytes()),
                        }
                    )
                )
                stage.rename(folder)
        path = folder / "vectors.npy"
        metadata = json.loads((folder / "metadata.json").read_bytes())
        if metadata["index"] != self.index_id or metadata["manifest"] != self.manifest_id:
            raise ValidationError("Foreign index.")
        check(path, metadata["sha256"])
        self.matrix_sha256 = metadata["sha256"]
        matrix = np.load(path, allow_pickle=False)
        if (
            matrix.shape != (len(self.docs), 384)
            or matrix.dtype != np.float32
            or not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-4)
        ):
            raise ValidationError("Invalid dense index.")
        return matrix

    def search(self, query: str, k: int) -> list[Hit]:
        query_tokens(query)
        if type(k) is not int or not 1 <= k <= self.settings.budget:
            raise ValidationError("Invalid dense search budget.")
        scores = self.matrix @ self.embed([query])[0]
        order = np.argsort(-scores, kind="stable")[:k]
        return [
            Hit(self.docs[i].document_id, self.docs[i].span_id, float(scores[i])) for i in order
        ]


if __name__ == "__main__":
    from ..ingest.manifest import load_dataset

    idx = Dense(load_dataset("scifact"), Settings.load())
    print(idx.index_id, idx.matrix.shape, idx.matrix_sha256)
