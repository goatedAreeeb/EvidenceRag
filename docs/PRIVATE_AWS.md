# Private AWS inference runbook

## Deployment boundary

[CloudFormation template](../infra/aws/private.yaml) for a small, intermittent workload in us-east-1. AWS template validation succeeded with parameters `Revision`, `UseCodeBuild` and `ImageDigest` and capability `CAPABILITY_IAM`. That check parses the template. It cannot confirm service availability, image pulls or Lambda cold starts. See the [V2 status](RELEASE_CHECKLIST.md) for actual evidence.

The browser viewer and optional Ollama model run on a trusted local machine. The cloud target accepts **direct, signed Lambda invocations** and returns the whole evidence report. It has no function URL, web listener, API Gateway, schedule or provisioned concurrency. Access is private through IAM. This design uses AWS service endpoints and does not provide a VPC-only network boundary. Inference requires no outbound connection. A local container test with networking disabled checks this separately.

## Cost review before creating anything

At US East (N. Virginia) example list prices on 28 December 2026, planning estimates in USD before credits, free allowances and taxes are below. They assume one private repository, x86 on-demand compute, basic logging, no cross-region copy and same-region image pulls. They are estimates and do not cap charges.

| Monthly usage | Trial | Moderate | Higher example |
|---|---:|---:|---:|
| [ECR](https://aws.amazon.com/ecr/pricing/) at $0.10 / GB-month | 1.5 GB | 2 GB | 4 GB |
| [CodeBuild](https://aws.amazon.com/codebuild/pricing/) at $0.005 / small Linux minute | 15 min | 20 min | 40 min |
| [Lambda](https://aws.amazon.com/lambda/pricing/) at $0.0000166667 / GB-second plus requests | 5 × 30 s × 4 GB | 100 × 10 s × 4 GB | 100 × 60 s × 4 GB |
| [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/) at $0.50 / GB ingested, $0.03 / GB-month stored | 0.01 GB | 0.03 GB | 0.1 GB |
| Approximate first month | $0.24 | $0.38 | $1.05 |

These usage amounts are assumptions. The local image at the release revision measured 1.60 GB uncompressed. Billable ECR storage uses the stored representation. Retained images cost money even when nobody invokes the function. The optional CodeBuild project limits each build to 20 minutes and one concurrent build. The template creates no recurring build. Additional versions, account logging policy and traffic can raise costs. Verify plan, credits, billing eligibility and approval before launch. Stop on any paid plan upgrade requirement. No hosted LLM is included.

## Rehearse without an AWS account

Use Docker with Linux containers. The build needs outbound access to official packages, the approved data sources and the pinned weights. The runtime tests use only container loopback. Run from the repository root on a Linux host.

```sh
docker build --platform linux/amd64 --provenance=false -t evidence:smoke .
bash infra/check_image.sh evidence:smoke
```

Both GitHub workflows run the [same script](../infra/check_image.sh) before any AWS authentication. The script uses a read-only filesystem, isolated loopback, 3,008 MiB of memory, no extra swap and a 1.7 CPU limit. It exercises the image's handler and mounts the current [runtime checks](../tests/research/runtime_smoke.py) read-only, even for a pinned older application revision. The runtime client delivers five requests in sequence. A local Docker run cannot reproduce Lambda image loading or predict its cold-start time.

The image contains the licensed research snapshot, derived index and models. Store it only in an approved private location. The [dataset terms](DATASET_CARD.md) and [model terms](RESEARCH_SETUP.md) still apply. Rebuild from the same reviewed revision for release and verify the new image digest. Host package updates may change image bytes.

## Authorized release

1. Obtain approval for the region, trial duration and cost. Use a scoped deployment principal with temporary credentials. Restrict who may start or override a build since the build runs Docker with privileges. Check service eligibility and the target account before creating a change set.
2. Use a dedicated stack named `evidencerag-v2` with the template above, the full approved Git SHA in `Revision`, and an empty `ImageDigest` only on initial creation. Preserve the current digest on subsequent builds. The default `UseCodeBuild=no` leaves only the private ECR repository during bootstrap. The optional AWS builder requires `UseCodeBuild=yes` and Linux capacity. Review the change set including IAM roles.
3. Choose a single private build path. The initial account had zero Linux CodeBuild concurrency. Its first build request was rejected before execution. The GitHub Actions path below covers that case. If using the optional CodeBuild project, start it once using the `Builder` output. Its bash build fetches the exact public commit, verifies HEAD, builds the CPU image and runs both policies before pushing. ECR login is the only wildcard permission. It confers the role's existing access.
4. Check build success and inspect the immutable tag equal to the Git SHA in the `Repository` output. Record the image digest and review security findings under the account's approved scanning policy. Stop on errors. Do not enable metered scanning without approval.
5. Update the same stack with that exact `sha256:…` digest. The first attempt at 4,096 MB was rolled back because the account limit is 3,008 MB. The template now uses 3,008 MB, below the original 4 GB cost estimate. Verify the change set creates only the log group, log-only execution role and 60-second Lambda, plus removal of the unused optional builder if applicable. After the function is active, allow only intended principals to invoke its specific ARN. Review any existing account-wide invoke grants. The stack creates no caller grants.
6. Invoke synchronously with `{"operation":"ready"}`. Check `status`, the 5,183-document count and both verifier IDs against [the measured configuration](../experiments/v2-audit.json). Send the following non-sensitive body. Check the policy ID, report digest and citations against the local counterpart. Verify that an out-of-scope corpus yields `INVALID_REQUEST` and no public endpoint exists. A successful Invoke API transport status alone does not verify the response body.
7. Record the revision, digest, region, outcome and measured cold and warm times in a private release record. Watch Lambda Errors, Throttles, Duration, Invocations and Max Memory Used. The two application log groups retain events for three days. Do not attach user payloads or whole reports to operational logs.

```json
{"corpus_id":"scifact","query":"Sleep deprivation impairs memory.","strategy":"hybrid","verifier":"v2","evidence_budget":20}
```

### Verify the private release

Use a synchronous client with a read timeout longer than the function timeout plus initialization time. Disable automatic retries during the check. After a lost response, inspect the platform reports before trying again. Distinguish the SDK request time from Lambda's execution duration. Record each timeout alongside successful requests.

| Request | Required result |
|---|---|
| Readiness | 5,183 documents and the reviewed manifest and policy IDs |
| Sample above, V1 and V2 separately | 20 hybrid candidates, a valid report digest and an abstention with no citations |
| V2 with `Physical activity is associated with lower blood pressure.` | A citation to document 11071351, sentence index 4, with an exact source substring and verified hashes |
| Same corpus field changed to `fixture` | Only `{"status":"error","code":"INVALID_REQUEST"}` |

The second statement is a regression input. Its machine verdict is unreviewed. Validate the report ID over the canonical body without `report_id`, and validate the citation ID using the score returned by that runtime. When comparing different runtimes, check the span, document, sentence, offsets, quote hash and stance separately. Even a small score difference changes both IDs. Never copy raw claims, abstracts or reports into CI or operational logs.

## GitHub Actions release when CodeBuild has no capacity

Use only the [approved release workflow](../.github/workflows/publish.yml). It checks out the pinned application revision, builds an image, and exercises both verifiers and the real runtime client over isolated loopback. The job has repository read and OIDC token permissions. The [publisher stack](../infra/aws/publisher.yaml) authorizes a temporary role limited to the original repository IDs, main branch, STS audience, a UTC cutoff and a single ECR repository. The job requests a 900-second role session after the local tests. Avoid creating a second OIDC provider if the account already has one. Review existing trust separately. Never remove a shared identity provider.

The [destination helper](../infra/aws/destination.py) uses PyNaCl sealed boxes to keep the account identifier and repository name out of public source and logs. No AWS secret enters the dispatch. On a trusted workstation, verify the repository, exact workflow, revision, run ID and current attempt. Obtain the single public recipient artifact name from that run. Its suffix is the public key. With PyNaCl 1.6.2, pipe a JSON object containing only `role` (temporary role ARN) and `repository` (ECR repository name) into `python infra/aws/destination.py seal --recipient PUBLIC_KEY`. Store only the encrypted output under `infra/aws/dispatch/RUN_ID-ATTEMPT.sealed` on main. The job reads only its own file, validates the destination format, masks identifiers and discards the one-run private key. GitHub OIDC handles AWS authentication independently. A new attempt requires a new recipient.

After confirming the immutable tag and digest in ECR, retire the temporary publisher stack and sealed dispatch. Check for unexpected changes to the dedicated identity resources before deleting. Retain the private image referenced by Lambda. The application itself has no publishing privilege.

## Recovery

If smoke checks fail, block further invocations by removing the relevant caller grants and restore the last known-good image digest using a reviewed stack update. Recheck readiness. A missing image or failed build leaves the previous release unchanged if its digest was preserved. For a temporary deployment, remove only the approved dedicated stack after confirming the exact account, region, stack ID and repository contents. The repository has `EmptyOnDelete` enabled. Deleting the stack removes that repository's images, log groups and roles. Verify stack deletion and the absence of remaining project storage. Billing data can lag.
