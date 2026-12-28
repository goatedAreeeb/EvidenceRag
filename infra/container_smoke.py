"""Exercise the exact private entry point offline before a deployment."""

from evidencerag.api.private import handler


def main():
    ready = handler({"operation": "ready"}, None)
    if ready["status"] != "ready" or ready["documents"] != 5183:
        raise RuntimeError("Index not ready")
    for version in ("v1", "v2"):
        res = handler(
            {
                "query": "Sleep deprivation impairs memory.",
                "corpus_id": "scifact",
                "verifier": version,
            },
            None,
        )
        if res["status"] != "ok" or res["report"]["verification_id"] != ready["verifiers"][version]:
            raise RuntimeError("Verifier unavailable")
    print("Private handler ready", ready["documents"], sorted(ready["verifiers"]))


if __name__ == "__main__":
    main()
