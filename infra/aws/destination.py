"""Pass non-secret ECR routing metadata to an ephemeral Actions runner.

Only an account-scoped role ARN and a repository name may enter the envelope.
AWS credentials are issued independently by OIDC on the runner.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from nacl.public import PrivateKey, PublicKey, SealedBox


def validated(payload: bytes) -> tuple[str, str, str]:
    data = json.loads(payload)
    if set(data) != {"role", "repository"}:
        raise ValueError("Expected only routing metadata.")
    role, repo = data["role"], data["repository"]
    matched = re.fullmatch(
        r"arn:aws:iam::([0-9]{12}):role/evidencerag-v2-publish-Publisher-[a-zA-Z0-9]+", role
    )
    if not matched or not re.fullmatch("evidencerag-v2-images-[a-z0-9]+", repo):
        raise ValueError("Destination outside approved scope.")
    return role, repo, matched[1]


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=("prepare", "seal", "open"))
    cli.add_argument("--recipient")
    args = cli.parse_args()
    if args.action == "seal":
        raw = sys.stdin.buffer.read(768)
        validated(raw)
        box = SealedBox(PublicKey(bytes.fromhex(args.recipient)))
        print(box.encrypt(raw).hex())
        return
    root = Path(os.environ["RUNNER_TEMP"])
    private = root / "destination.key"
    if args.action == "prepare":
        key = PrivateKey.generate()
        with os.fdopen(os.open(private, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
            f.write(bytes(key))
        recipient = bytes(key.public_key).hex()
        (root / "recipient.txt").write_text(recipient, encoding="ascii")
        print("recipient=" + recipient)
        return
    key = PrivateKey(private.read_bytes())
    private.unlink()
    raw = SealedBox(key).decrypt(bytes.fromhex(sys.stdin.read(2048).strip()))
    role, repo, account = validated(raw)
    registry = account + ".dkr.ecr.us-east-1.amazonaws.com"
    for value in (account, repo, role, registry):
        print("::add-mask::" + value)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf8") as out:
        print(f"role={role}\nregistry={registry}\nrepository={repo}", file=out)


if __name__ == "__main__":
    main()
