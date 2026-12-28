import unittest
from pathlib import Path


class DeploymentTests(unittest.TestCase):
    def test_private_iam_only(self):
        spec = Path("infra/aws/private.yaml").read_text("utf8")
        for value in (
            "AWS::Lambda::Url",
            "AWS::Lambda::Permission",
            "AWS::ApiGateway",
            "AWS::EC2::",
            "AWS::ECS::",
            "AWS::Events::",
            "AdministratorAccess",
        ):
            self.assertNotIn(value, spec)
        self.assertIn("ImageTagMutability: IMMUTABLE", spec)
        self.assertIn("AWS::Lambda::Function", spec)
        self.assertIn("@${ImageDigest}", spec)
        self.assertIn("TimeoutInMinutes: 20", spec)
        runtime = spec.split("  RuntimeIdentity:", 1)[1]
        self.assertNotIn("Resource: '*'", runtime)
        self.assertNotIn("ecr:", runtime)

    def test_private_image_context(self):
        ignore = Path(".dockerignore").read_text("utf8").splitlines()
        self.assertEqual(ignore[0], "**")
        for prefix in ("!.git", "!artifacts", "!data/raw", "!.env", "!tests/"):
            self.assertFalse(any(line.startswith(prefix) for line in ignore))
        docker = Path("Dockerfile").read_text("utf8")
        self.assertNotIn("COPY . ", docker)
        self.assertIn("USER 10001:10001", docker)
        self.assertIn("evidencerag.api.private.handler", docker)
