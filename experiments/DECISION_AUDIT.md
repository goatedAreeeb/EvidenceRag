# How often did the verdict and its evidence agree with SciFact?

**Completed 30 December 2026 · Exploratory replay · decision-audit-v1**

V2 gave a correct support or contradiction verdict with a complete annotated rationale on **23 of 150 development claims**. Counting rationale recovery alone gives 33. The other ten reports contained opposing citations and returned conflict. A reader looking for a defensible answer needs to know the difference.

## Question and comparison

How much of the previously measured increase in rationale recovery survives when the model must also choose the right direction? This question was asked after seeing the [internal comparison](V2_RESULTS.md). It does not replace the [prespecified criteria](V2_PROTOCOL.md). The original 300-question V1 study was left separate. No model was fitted, rescored or selected.

| Same 150 claims in both columns | V1 | V2 |
|---|---:|---:|
| Abstained | 140 | 53 |
| Conflicting report | 1 | 14 |
| Support or contradiction answer | 9 | 83 |
| Correct verdict with a complete rationale | 2 | 23 |
| Correct verdict without a complete rationale | 2 | 21 |
| Wrong verdict among these answers | 5 | 39 |
| Correct with complete rationale per answer | 2/9 (22.2%) | 23/83 (27.7%) |
| Correct with complete rationale per input claim | 2/150 (1.3%) | 23/150 (15.3%) |

The three outcome counts under the answer row partition those answers. Each requires comparing the predicted direction with the human label. A complete rationale requires **all** document, sentence and stance triples from at least one annotated alternative. The metric permits extra citations. A missing annotation does not prove that a quote is invalid. A correct abstention earns credit in overall accuracy and earns no credit as a supported directional answer.

Across **all 150 paired inputs**, the exploratory difference was +14.0 percentage points. The 95% cluster bootstrap interval was +8.2 to +20.4 points, using 91 connected groups, 2,000 draws and seed 20261228. Conditional percentages use different subsets of 9 and 83 answers. Inferring a precision gain from that comparison would be unwarranted. The original overall accuracy interval spans −4.5 to +19.0 points. Always abstaining matches 64/150 labels, equal to V1 and below V2's 75/150.

## What changed for readers

Of the 140 V1 abstentions, V2 kept 53, returned conflict on 10, gave a correct and fully evidenced answer on 21, matched the label alone on 20 and gave an incorrect verdict on 36. Both previously correct and fully evidenced answers were retained. This trade-off is visible in the [transition counts](decision-audit.json).

Only 5 of 86 evidence-bearing claims required multiple sentences in every annotated alternative. V2 selects at most one sentence per side, so these five cannot meet the joint criterion. Fixing this restriction alone would leave at least 58 of the 86 cases unresolved at current performance. Investigate errors on single-sentence cases first using fresh development examples. Preserve this audit for reporting only.

**Decision** · Keep V2 experimental. Use the viewer to locate and read sources. Neither policy has demonstrated reliable autonomous fact checking. This analysis uses previously examined development data and incomplete evidence labels. There was no independent reader panel, additional ablation, or new test set.

## Reproduction and provenance

The [replay code on main](https://github.com/goatedAreeeb/EvidenceRag/commit/02880dfd55540adc725a74be301a0ab1abb5b812) reads the saved predictions from the [original comparison](https://github.com/goatedAreeeb/EvidenceRag/commit/04666833dd6828dab4927bb2c83ffcabe70c370d). The [source record](v2-audit.json) specifies dataset, partitions, policies, model hash, index, CPU, software versions and original scoring parameters. See the [dataset card](../docs/DATASET_CARD.md) for attribution. The [new record](decision-audit.json) binds canonical JSON hashes of that record and the saved rows to the annotation archive hash. The row digest was recorded retrospectively. It cannot establish the original row file's chain of custody.

The standard-library replay rebuilds the frozen development groups, aligns claim text by ID against the training annotations, validates link bounds and uniqueness, and reconstructs the stance and rationale flags. It checks both complete historical score summaries, pairs by ID and compares the output with the stored result. A local repeat took 2.12 s inside CPython 3.12.8 on Windows, Intel Family 6 Model 183. No GPU, network or model loading was used. The only stochastic step was clustered resampling.

From the repository root in PowerShell, with the original ignored `artifacts/v2-audit/rows.json`, verified SciFact archive and labels already present, run

```powershell
$env:PYTHONPATH = 'src'
python -m eval.evidence_audit
```

Individual predictions stay local. A new checkout can verify the public counts, outcome definitions, failure handling and interactive view with just Python 3.12. Reproducing historical decisions separately requires the [original environment and input files](V2_RESULTS.md#reproduce). A fresh run may have different timings and file hashes.

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests -p test_evidence_audit.py
python -m unittest discover -s tests -p test_dashboard.py
python -m eval.preview
```

## Can the dashboard still respond during inference?

A separate local check on the same machine issued five sequential bursts. Each burst started four V2 checks of the same public demo input and one benchmark read together. Clearing the session between bursts prevented report reuse. **5/20 answers succeeded uncached, 15/20 returned retryable HTTP 429 BUSY, and 5/5 benchmark reads returned HTTP 200 with the expected count.** Elapsed time per burst was 2,118, 586, 557, 531 and 514 ms. Startup was excluded. The first call included model warm-up.

This is a small in-process contention test. It measures neither production traffic nor network latency. Scheduling can change the precise counts. The application permits one inference at a time and rejects overlapping work. Use separate workers with bounded admission and measured queue deadlines before promising concurrent inference.

The local research environment used FastAPI 0.111.0, HTTPX 0.28.1, PyTorch 2.3.1 CPU, Transformers 4.41.2 and the reviewed weights. This diagnostic has one fixed input and no sampling. With local assets and index available, set `PYTHONPATH=src`, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=4`, `MKL_NUM_THREADS=4`, `TOKENIZERS_PARALLELISM=false`, `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`. Run the following Python from the project root.

```python
import asyncio
from collections import Counter
from time import perf_counter

import httpx

from evidencerag.api.routes import create_app


async def check():
    transport = httpx.ASGITransport(app=create_app())
    body = dict(corpus_id="scifact", verifier="v2", query="Sleep deprivation impairs memory.")
    counts = Counter()
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as c:
        for _ in range(5):
            c.cookies.clear()
            start = perf_counter()
            *answers, stats = await asyncio.gather(
                *(c.post("/v1/answers", json=body) for _ in range(4)), c.get("/v1/experiments")
            )
            assert stats.status_code == 200 and stats.json()["audit"]["v2"]["joint"] == 23
            for r in answers:
                if r.status_code == 200:
                    assert r.headers["X-Report-Cache"] == "miss"
                else:
                    assert r.status_code == 429 and r.json()["error"]["code"] == "BUSY"
                    assert r.json()["error"]["retryable"]
                counts[r.status_code] += 1
            print([r.status_code for r in answers], stats.status_code, round(1000*(perf_counter()-start)))
        print(counts)


asyncio.run(check())
```
