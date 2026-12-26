# EvidenceRAG — Risk Register

**Status:** Gate 1 review on 25 December 2026. Residual risks remain open for later gates.

The developer owns these risks. At Gate 1 the [dataset card](DATASET_CARD.md) records the overlap quarantine and license review. The [benchmark](../experiments/GATE_1_BM25.md) separates retrieval quality from verification and records misses. Confirm the Git identity before any commit. Future gates still need independent claim judgments, security checks for generated outputs and a held-out evaluation.

| ID | Risk | Initial priority | Mitigation / evidence required | Status |
| --- | --- | --- | --- | --- |
| R-01 | Retrieval relevance mistaken for factual support | High | Use separate verification evaluation and manual audit. | Open |
| R-02 | Test-set prompt tuning | High | Freeze holdout and version all configs. | Open |
| R-03 | Restricted paper content | Medium | Respect corpus license; no unauthorized uploads or redistribution. | Open |
| R-04 | Slow multi-stage retrieval | Medium | Cap budgets, profile stages and expose quality-latency alternatives. | Open |
| R-X1 | Over-scoping and missed deadlines | High | Complete first vertical slice; defer optional stack additions; gate reviews. | Open |
| R-X2 | Misleading resume or benchmark claim | High | Publish measured numbers only, include protocol, sample counts and limits. | Open |
| R-X3 | GitHub credentials or artifact leakage | High | Repo-local verified identity, secrets ignored, artifact review before remote. | Open |
| R-X4 | External usage cost or availability | Medium | Mocks/local default, explicit budget and provider authorization. | Open |

Review triggers: new external provider, dataset license change, unexpected performance, security issue, deployment failure, or material scope change. Assign mitigation owners and dates when implementation begins. Record residual risk and acceptance rather than silently closing unresolved issues.
