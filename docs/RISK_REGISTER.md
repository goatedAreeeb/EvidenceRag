# EvidenceRAG — Risk Register

**Status** · Local research review, 27 December 2026.

The developer owns these risks. At Gate 1 the [dataset card](DATASET_CARD.md) records the overlap quarantine and license review. The [benchmark](../experiments/GATE_1_BM25.md) separates retrieval quality from verification and records misses. The [frozen evaluation](../experiments/GATE_6_EVALUATION.md) records high abstention and low evidence recall. The [security review](SECURITY_AND_PRIVACY.md) separates the historical study environment from the local viewer.

| ID | Risk | Initial priority | Mitigation / evidence required | Status |
| --- | --- | --- | --- | --- |
| R-01 | Retrieval relevance mistaken for factual support | High | Show evaluation results, abstentions and exact quotes. Review source meaning manually. | High residual risk |
| R-02 | Test-set prompt tuning | High | [Source and split lock](../configs/study.json) verified. | Controlled for this study |
| R-03 | Restricted paper content | Medium | Respect corpus license; no unauthorized uploads or redistribution. | Open |
| R-04 | Slow multi-stage retrieval | Medium | Measured P95 below the study limit. Larger corpora untested. | Monitored |
| R-X1 | Over-scoping and missed deadlines | High | All six gates have executable evidence. | Closed for local scope |
| R-X2 | Misleading resume or benchmark claim | High | Publish measured numbers only, include protocol, sample counts and limits. | Open |
| R-X3 | GitHub credentials or artifact leakage | High | Repo-local verified identity, secrets ignored, artifact review before remote. | Open |
| R-X4 | External usage cost or availability | Medium | Mocks/local default, explicit budget and provider authorization. | Open |

Review triggers: new external provider, dataset license change, unexpected performance, security issue, deployment failure, or material scope change. The repository owner reviews these risks before any release beyond local use. Record residual risk and acceptance rather than silently closing unresolved issues.
