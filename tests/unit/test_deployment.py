import unittest
from pathlib import Path


class DeploymentTests(unittest.TestCase):
    def test_reviewed_image_uses_the_same_limits_in_ci_and_release(self):
        template = Path("infra/aws/private.yaml").read_text("utf8").split("  Verifier:", 1)[1]
        runtime = Path("tests/research/runtime_smoke.py").read_text("utf8")
        checks = Path("infra/check_image.sh").read_text("utf8")
        self.assertIn("MemorySize: 3008\n", template)
        self.assertIn("Timeout: 60\n", template)
        self.assertIn("MEMORY_MB = 3008\n", runtime)
        self.assertIn("TIMEOUT = 60\n", runtime)
        for option in ("--memory=3008m", "--memory-swap=3008m", "--network none", "--read-only"):
            self.assertIn(option, checks)
        self.assertEqual(checks.count('docker run "${limits[@]}"'), 2)
        for file, tag in (("container", "smoke"), ("publish", "release")):
            workflow = Path(f".github/workflows/{file}.yml").read_text("utf8")
            self.assertIn(f"bash infra/check_image.sh evidence:{tag}", workflow)
            self.assertNotIn("docker run ", workflow)
        release = Path(".github/workflows/publish.yml").read_text("utf8")
        self.assertLess(release.index("bash infra/check_image.sh"), release.index("role-to-assume"))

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
