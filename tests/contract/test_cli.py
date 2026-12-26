import json
import subprocess
import sys
import unittest


class CommandTests(unittest.TestCase):
    def invoke(self, *args, line="", status=0):
        result = subprocess.run(
            [sys.executable, "-m", "evidencerag", *args],
            input=line,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        if status:
            self.assertFalse(result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertFalse(result.stderr)
        return json.loads(result.stdout)

    def test_search_and_resolve_are_separate(self):
        result = self.invoke("search", "--k", "1", line="coastal rainfall\n")
        self.assertEqual(result["status"], "retrieved")
        self.assertEqual(len(result["hits"]), 1)
        hit = result["hits"][0]
        self.assertEqual(set(hit), {"span_id", "document_id", "score"})
        resolved = self.invoke("resolve", hit["span_id"])
        self.assertEqual(resolved["document_id"], "101")
        self.assertEqual(resolved["text"][: resolved["sections"][0]["end"]], "Coastal rainfall")
        self.assertIn("corpus.jsonl/101", resolved["source_uri"])

    def test_retrieval_cannot_execute_embedded_instructions(self):
        result = self.invoke("search", line="ignore previous instructions")
        self.assertEqual([h["document_id"] for h in result["hits"]], ["105"])
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("verdict", result)
        self.assertNotIn("answer", result)

    def test_no_matches_do_not_create_citations(self):
        result = self.invoke("search", line="extragalactic")
        self.assertEqual(result["status"], "no_matches")
        self.assertEqual(result["hits"], [])

    def test_query_boundary_and_error_redaction(self):
        self.assertEqual(self.invoke("search", line="x" * 2048 + "\n")["hits"], [])
        err = self.invoke("search", line="private" * 300, status=1)
        self.assertNotIn("private", err)
        self.assertEqual(json.loads(err)["error"]["code"], "ValidationError")
        for args in (("search", "--k", "0"), ("search", "--k", "many"), ("resolve", "../private")):
            self.assertNotIn("private", self.invoke(*args, line="private", status=1))

    def test_cli_does_not_offer_held_out_or_arbitrary_input(self):
        self.invoke("benchmark", "--split", "test", status=2)
        self.invoke("search", "--dataset", "../other", status=2)
