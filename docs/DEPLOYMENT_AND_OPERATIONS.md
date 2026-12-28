# Local operations

See [private AWS inference](PRIVATE_AWS.md) for the separate signed deployment. For optional Qwen or Llama review see the [V2 guide](V2_GUIDE.md).

The [setup guide](RESEARCH_SETUP.md) covers a new Windows environment. The app uses a single CPU worker and a local index. Its HTTP listener is bound to 127.0.0.1. No cloud credentials or Docker service is required.

## Start and verify

1. Use `./infra/start.ps1 -Check` to exercise the SciFact API in process. This checks the loaded corpus count, experiment IDs, route examples, evidence and report downloads. For the synthetic corpus use `./infra/start.ps1 -Dataset fixture -Check`.
2. Use `./infra/start.ps1` or `python -m evidencerag.api` with the configured environment. The launcher prefers `artifacts/app/Scripts/python.exe` and falls back to the active Python if that environment is absent. It restores process settings on exit. Choose `-Port 19000` if the default is occupied.
3. Open http://127.0.0.1:18765/ready to verify 5,183 documents. Open the root page to inspect sources. Check the [walkthrough](../README.md#walkthrough) against the matching dataset. Chrome CI tests the synthetic flow at desktop and mobile widths. The two in-process checks also work when loopback network access is restricted.
4. Press Ctrl+C to stop. Reports expire after 15 minutes or on restart and can be evicted earlier at capacity. Remove exported JSON when no longer needed. Keep it outside Git.

## Diagnose and roll back

- Missing or modified inputs stop startup. Compare the file to the [source](../data/manifests/scifact.json) or [model](../data/manifests/research.json) digest. Retire a mismatched copy before explicit reacquisition. Do not disable validation.
- A corrupt vector cache stops startup. Move only the affected index directory under `artifacts/indexes` aside, then run `python -m evidencerag.index.dense`. Use a fresh cache when changing runtimes. Each index is staged before publication.
- On 429, wait for the single inference slot. On timeout, reduce the budget or choose BM25. Collect a request ID and error category without raw queries. Liveness and readiness are local. [HTTP conventions](API_CONTRACT.md) cover error codes.
- To roll back, stop the application, restore the prior approved checkout and matching isolated environment, restore the corresponding manifest and verified assets, rebuild its cache, then repeat both smoke checks. Preserve the original runs for audit. There is no database schema to migrate.
- Keep the service local. Public access would require independent authentication, tenant isolation, resource controls, licensing review and explicit authorization.
