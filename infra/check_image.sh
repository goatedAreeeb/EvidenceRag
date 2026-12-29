#!/usr/bin/env bash
# Use the current checks even when the release workflow builds an older reviewed revision.
set -euo pipefail
image=${1:?Expected a local image tag}
limits=(--rm --pull=never --network none --memory=3008m --memory-swap=3008m --cpus=1.7
        --read-only --tmpfs /tmp:rw,nosuid,size=384m --entrypoint python)
docker run "${limits[@]}" "$image" container_smoke.py
docker run "${limits[@]}" -v "$PWD/tests/research/runtime_smoke.py:/check.py:ro" \
  "$image" /check.py
