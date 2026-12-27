import unittest

from eval.assessment import aggregate, annotation, assess, clusters, paired, summarize

from evidencerag.core import ValidationError
from evidencerag.ingest.manifest import Question


class AssessmentTests(unittest.TestCase):
    def test_stance_and_complete_sets(self):
        gold = annotation({"a": [{"label": "SUPPORT", "sentences": [0, 2]}]}, {"a": 3})
        a = assess("a", gold, "support", {("a", 0, "support"), ("a", 2, "contradiction")})
        b = assess("b", annotation({}, {}), "insufficient", set())
        self.assertEqual((a["matches"], a["complete"]), (1, 0))
        s = summarize([dict(x, ms=1, query_tokens=1, checked=1) for x in (a, b)])
        self.assertEqual(s["accuracy"], 1)
        self.assertEqual(s["citation_precision"], 0.5)
        self.assertEqual(s["evidence_recall"], 0.5)
        self.assertEqual(s["directional_coverage"], 0.5)
        self.assertEqual(s["abstention_precision"], 1)
        self.assertIsNone(s["classes"]["contradiction"]["recall"])
        with self.assertRaises(ValidationError):
            annotation({"a": [{"label": "SUPPORT", "sentences": [3]}]}, {"a": 3})

    def test_grouped_resampling_and_aggregation(self):
        questions = tuple(
            Question(key, text, frozenset([doc]))
            for key, text, doc in [
                ("1", "one", "a"),
                ("2", "two", "a"),
                ("3", "two", "b"),
                ("4", "four", "c"),
            ]
        )
        groups = clusters(questions)
        self.assertEqual(groups, [["1", "2", "3"], ["4"]])
        result = paired(groups, dict.fromkeys("1234", 0.25), 42, 100)
        self.assertEqual((result["p025"], result["p975"]), (0.25, 0.25))
        self.assertEqual(aggregate(["support", "contradiction"]), "conflict")
        self.assertEqual(aggregate(["support", "insufficient"]), "insufficient")
