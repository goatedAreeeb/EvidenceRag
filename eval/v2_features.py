"""Extract training features without opening the claim annotations."""

from pathlib import Path

from evidencerag.core import encode, fingerprint
from evidencerag.ingest.manifest import load_dataset
from evidencerag.retrieval.engine import Engine
from evidencerag.verify.claims import Verifier
from evidencerag.verify.features import FEATURES, extract_pairs

from .v2_split import partitions, summary

PATH = Path("artifacts/v2-features.json")


def key(engine: Engine, verifier: Verifier, split: dict) -> str:
    return fingerprint(
        [
            summary(split),
            engine.dense.index_id,
            verifier.policy.identity,
            FEATURES,
            Path("src/evidencerag/verify/features.py").read_text("utf8"),
        ]
    )


def main() -> None:
    data = load_dataset("scifact")
    split = partitions(data)
    print(summary(split), flush=True)
    engine = Engine(data)
    base = Verifier(data, engine.dense.tokenizer)
    ids = {k for n in ("fit", "calibration") for g in split[n] for k in g}
    rows = {}
    for q in data.development:
        if q.query_id not in ids:
            continue
        pairs = extract_pairs(base, engine.dense, q.text, engine.search(q.text, "hybrid", 20))
        rows[q.query_id] = [[p.sentence.span_id, p.sentence.number, p.values] for p in pairs]
        if len(rows) % 50 == 0:
            print(len(rows), "/", len(ids), flush=True)
    PATH.write_bytes(encode({"key": key(engine, base, split), "rows": rows}))


if __name__ == "__main__":
    main()
