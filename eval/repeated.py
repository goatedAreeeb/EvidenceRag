"""In-process ASGI timings on development questions, including the exact-repeat path."""

import asyncio
import json
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import httpx
import torch

from evidencerag.api.routes import create_app
from evidencerag.core import ValidationError, fingerprint
from evidencerag.ingest.manifest import load_dataset
from evidencerag.metrics import latency_ms

from .v2_split import SEED, partitions


async def measure() -> dict:
    torch.manual_seed(SEED)
    data = load_dataset("scifact")
    questions = {q.query_id: q.text for q in data.development}
    ids = [group[0] for group in partitions(data)["fit"][:24]]
    transport = httpx.ASGITransport(app=create_app())
    samples = {"miss": [], "hit": []}
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        ready = (await client.get("/ready")).json()
        for qid in ids:
            body = {"query": questions[qid], "corpus_id": "scifact", "verifier": "v2"}
            previous = None
            for mode in samples:
                start = perf_counter()
                response = await client.post("/v1/answers", json=body)
                elapsed = (perf_counter() - start) * 1000
                if response.status_code != 200 or response.headers.get("x-report-cache") != mode:
                    raise ValidationError("Unexpected inference or cache response.")
                if previous is not None and previous != response.content:
                    raise ValidationError("Unstable report payload.")
                previous = response.content
                samples[mode].append(elapsed)
    return {
        "dataset": data.manifest_id,
        "policy": ready["v2_verification_id"],
        "retrieval": ready["retrieval_id"],
        "seed": SEED,
        "n": len(ids),
        "ids": fingerprint(ids),
        "threads": torch.get_num_threads(),
        "cpu": platform.processor(),
        "python": platform.python_version(),
        "dependencies": {
            k: version(k) for k in ("httpx", "torch", "numpy", "transformers", "fastapi")
        },
        "method": "One sequential in-process ASGI client. Startup excluded. First 24 fit groups.",
        "latency_ms": {k: latency_ms(v) for k, v in samples.items()},
    }


if __name__ == "__main__":
    result = asyncio.run(measure())
    Path("artifacts/v2-repeated.json").write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf8"
    )
    print(result["latency_ms"])
