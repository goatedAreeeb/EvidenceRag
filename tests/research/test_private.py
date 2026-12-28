import unittest
from unittest.mock import patch

from evidencerag.api.private import handler


class PrivateTests(unittest.TestCase):
    def test_reject_before_loading(self):
        data = {"query": "private", "corpus_id": "scifact"}
        with patch("evidencerag.api.private.services") as factory:
            for body in [
                None,
                [],
                {"operation": "ready", "extra": True},
                {**data, "corpus_id": "fixture"},
                {**data, "query": " "},
                {**data, "x": "private"},
                {**data, "query": "x" * 20000},
                {**data, "verifier": "v2", "strategy": "bm25"},
            ]:
                self.assertEqual(
                    handler(body, None), {"status": "error", "code": "INVALID_REQUEST"}
                )
            factory.assert_not_called()

    def test_error_redaction(self):
        with (
            patch("evidencerag.api.private.services", side_effect=ValueError("sensitive")),
            self.assertLogs("evidencerag.api.private", level="ERROR") as logs,
            self.assertRaisesRegex(RuntimeError, "^Inference unavailable$"),
        ):
            handler({"operation": "ready"}, None)
        self.assertNotIn("sensitive", str(logs.output))
