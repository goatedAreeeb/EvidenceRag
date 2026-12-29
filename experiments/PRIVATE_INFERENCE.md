# Private Lambda verification, 29 December 2026

**Status — warm checks passed, cold-start reliability remains open.** This is an operational check of an on-demand, IAM-authenticated Lambda. It does not measure scientific accuracy. No claims from the protected test set were selected for this check.

## Protocol

Experiment `private-20261229` compares the [deployed application](https://github.com/goatedAreeeb/EvidenceRag/commit/420b6540c2a0f25beccf95a599e6a9d0a6afc3c0) on `main` with the local handler. The [stack revision](https://github.com/goatedAreeeb/EvidenceRag/commit/677bb039b8d337b76afb5a8df9259aed82ac597b) configured 3,008 MB, x86-64 and a 60-second timeout in us-east-1. The resolved image digest matched the single immutable private image tagged with the application commit. There was no function URL, resource policy, event source mapping or provisioned concurrency. These checks do not enumerate account-wide caller grants.

The [reviewed manifest and verifier IDs](v2-audit.json) and [retrieval configuration](retrieval-held-out.json) identify the 5,183-abstract snapshot and model policies. The image used the [application pins](../requirements-app.txt) with CPU PyTorch. The Windows comparison used CPython 3.12.8, NumPy 1.26.4, PyTorch 2.3.1 and Transformers 4.41.2. The two statements are fixed regression inputs. There was no random sampling, training, threshold selection, ablation or new annotation.

## Results

The initial readiness request resulted in two timed-out executions at 60,000 ms each, followed by a successful platform report at 59,044.956 ms. The client did not retain that response. A separate readiness request returned the expected body. The first timeout occurred during initialization. The second reached the handler. A successful stack update alone would have missed these failures.

The table shows the five subsequently inspected responses. Durations come from the Lambda platform reports, rounded to the nearest millisecond. They exclude client and network overhead.

| Check | Outcome | Duration (ms) |
|---|---|---:|
| Warm readiness | Document count, dataset and both policy IDs matched | 3 |
| V2, abstention input | 20 candidates, no citations, report ID matched local | 6,434 |
| V1, same input | 20 candidates, no citations, report ID matched local | 39 |
| V2, citation input | 20 candidates, one exact citation, same stance and source | 764 |
| Foreign corpus | Rejected with `INVALID_REQUEST` | 1 |

Peak reported memory use across these eight executions was 1,304 MB. All three report digests were verified against the returned bodies. Document 11071351, sentence index 4, offsets [959, 1224) and the quote hash matched locally. The V2 score was 0.1819257814 on Lambda and 0.1819257305 locally. The citation and report IDs bind the exact score. Substituting the cloud score in both places and its verified citation ID in a local diagnostic copy reproduced the cloud report digest. The source comparison passed despite the numerical difference. Neither score demonstrates that the model's interpretation is correct.

## Reproduction and decision

From the repository root on Linux, use the [reviewed sources and acquisition terms](../docs/PRIVATE_AWS.md#rehearse-without-an-aws-account) and run the [release checks](https://github.com/goatedAreeeb/EvidenceRag/commit/9dab96b5f148839e3fbce12dba137ec4601adb91).

```sh
docker build --platform linux/amd64 --provenance=false -t evidence:smoke .
bash infra/check_image.sh evidence:smoke
```

The [five request cases](../docs/PRIVATE_AWS.md#verify-the-private-release) can be repeated on an authorized private deployment. The local release record under ignored `artifacts/` retains the image digest, policy IDs, hashes and timing measurements. It contains no raw reports. A single sequential run cannot estimate a latency distribution or compare the speed of the verifiers. The first model request can incur additional loading. Investigate cold starts before relying on unattended use. Keep V1 as the default.
