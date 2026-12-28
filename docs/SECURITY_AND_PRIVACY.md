# Security, privacy and responsible use

The [V2 browser](V2_GUIDE.md) reuses reports only in the requesting session with a 15-minute read limit. Expired entries are removed on access. Ratings stay in the page and the optional export contains identifiers and labels. With review enabled, the user may send one cited sentence and claim to the fixed local Ollama listener. The graph disables tracing, rejects unrecognized fields, and has no tool privileges. Pattern filtering cannot eliminate prompt injection. A model's disagreement is advisory. Use a trusted local process and non-sensitive inputs.

The separate [AWS handler](PRIVATE_AWS.md) depends on IAM and accepts synchronous requests for a fixed corpus. It holds no report cache and does not run Ollama. The container includes licensed research assets and is private. Deployment images never go to a public registry. The publisher has no Lambda deployment or account administration permission.

## Local trust boundary

EvidenceRAG is a single-user research tool. Use a trusted, access-controlled checkout and non-sensitive claims. Only the bundled synthetic fixture and the reviewed SciFact snapshot are supported. Keep the loopback API off public networks. Session cookies isolate report reads within one process. They provide no account authentication or protection from other local applications that can read process or browser data.

## Input and evidence controls

- Source loaders verify known locations, file sizes and SHA-256 digests. The SciFact archives remain local. No uploaded documents, arbitrary download URLs or caller-controlled file paths are accepted. The [acquisition suite](../tests/contract/test_sources.py) checks integrity and failure paths.
- The model loader uses verified safetensors and local BERT implementations. No pickled model or remote model code runs. Passages enter a classifier or renderer as data. The planner uses at most three filtered title terms. There is no execution channel for retrieved text. Pattern filters alone cannot detect all malicious wording.
- The viewer uses text nodes and a same-origin content policy. Citation identity binds the claim, dataset, verifier, stance, offsets, quote digest and score. The API resolves only known spans. The [verification suite](../tests/research/test_verification.py) rejects rewritten quotes, changed claims and foreign IDs.
- The [API](API_CONTRACT.md) enforces loopback host and origin checks, input lengths, bounded work and generic errors. Only one inference runs at a time. A timeout can leave CPU work finishing in the background. [Contract tests](../tests/research/test_api.py) cover invalid requests, report isolation, deadlines and redaction.
- A high score or valid span cannot establish entailment. In the [study](../experiments/GATE_6_EVALUATION.md), the verifier reversed an independently labelled rationale. Read the original sources and avoid using these outputs alone for consequential decisions.

## Retention

The web server disables access logs and marks successful responses no-store. It keeps up to 64 report payloads in memory across sessions. Restart to clear them. Exports contain user input, quotes, model metadata and search steps. Keep them private and outside Git. CLI search and benchmark artifacts omit raw text, while explicit resolution prints text. See the [dataset card](DATASET_CARD.md) for local file retirement. CI uploads synthetic viewer screenshots, aggregate dashboard views and direct dependency audit metadata. It never uploads model files, downloaded articles or private inputs.

## Dependency review

The [historical run](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52060147381) reported 47 advisory records across the pinned torch and Transformers releases. The [old requirements](../requirements-research.txt) are retained for historical reproduction in isolation. Avoid serving that environment. No claim is made about the reachability of individual advisories.

Use the [application requirements](../requirements-app.txt) for new installs. The [workflow](../.github/workflows/viewer.yml) checks dependency consistency and scans the pinned direct packages with pip-audit. The [27 December app run](https://github.com/goatedAreeeb/EvidenceRag/actions/runs/52072896210) reported no known advisories against the ten pinned application dependencies. The scan does not cover every transitive dependency, system package, browser or future disclosure. Review again before any network exposure or new release. Use separate environments and rebuild the local vector index when changing runtimes.

## Release scope

The repository contains code, configuration, synthetic examples and summary measurements. The [model manifest](../data/manifests/research.json) and [dataset card](DATASET_CARD.md) record attribution and licensing. Do not redistribute protected source material. Changes to the corpus, external inference, hosting, package publication, paid services or multi-user access require a separate review. No provider secrets are required.
