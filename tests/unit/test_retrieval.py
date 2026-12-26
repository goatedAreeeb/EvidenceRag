import math
import unittest
from dataclasses import replace

from evidencerag.core import ValidationError, tokens
from evidencerag.index.bm25 import BM25, Config
from evidencerag.ingest.manifest import Passage, load_dataset
from evidencerag.metrics import latency_ms, score


class BM25Tests(unittest.TestCase):
    def setUp(self):
        self.data = load_dataset("fixture")
        self.index = BM25(self.data, Config.load())

    def test_unicode_and_punctuation(self):
        self.assertEqual(tokens("Straße—A_B 3.5 °C"), ["strasse", "a", "b", "3", "5", "c"])

    def test_hand_calculated_term_weight_and_repeat(self):
        # "soil" occurs once, in a 12-token document. Fixture average length is 12.
        hits = self.index.search("SOIL", 5)
        self.assertEqual([h.document_id for h in hits], ["102"])
        self.assertAlmostEqual(hits[0].score, math.log(7 / 1.5))
        self.assertAlmostEqual(self.index.search("soil soil", 1)[0].score, 2 * hits[0].score)

    def test_ties_use_external_id_and_obey_budget(self):
        passages = [Passage.create("scope", doc, "same", "text") for doc in ("z", "a")]
        data = replace(self.data, passages={p.span_id: p for p in passages})
        index = BM25(data, Config(1.2, 0.75, (1, 2)))
        self.assertEqual([h.document_id for h in index.search("same", 2)], ["a", "z"])
        self.assertEqual(index.search("same", 1)[0].document_id, "a")
        with self.assertRaises(ValidationError):
            index.search("same", 3)

    def test_rebuild_and_case_independent_order(self):
        before = self.index.search("coastal rainfall", 5)
        self.assertEqual([h.document_id for h in before], ["101", "102"])
        after = BM25(load_dataset("fixture"), Config.load()).search("Rainfall, COASTAL", 5)
        self.assertEqual(before, after)

    def test_no_zero_score_padding_or_out_of_vocabulary_references(self):
        self.assertEqual(self.index.search("extragalactic", 50), [])
        self.assertEqual(len(self.index.search("forest", 50)), 1)

    def test_invalid_input(self):
        for query, k in (
            ("", 1),
            ("!!", 1),
            ("x\0", 1),
            ("x" * 2049, 1),
            ("x", True),
            ("x", 0),
            ("x", 51),
        ):
            with self.assertRaises(ValidationError):
                self.index.search(query, k)

    def test_config_boundaries_and_identity(self):
        for args in (
            (0, 0, (1,)),
            (1, -1, (1,)),
            (1, 0, ()),
            (1, 1, (1, 1)),
            (1, 1, (51,)),
            (1, 1, (True,)),
            (float("nan"), 1, (1,)),
        ):
            with self.assertRaises(ValidationError):
                Config(*args)
        self.assertNotEqual(Config(1, 0, (1,)).config_id, Config(1, 0, (2,)).config_id)


class MetricTests(unittest.TestCase):
    def test_binary_metrics_partial_at_cutoff(self):
        values = score(["x", "a", "b"], frozenset({"a", "b"}), (1, 2, 3))
        self.assertEqual(values["Recall@1"], 0)
        self.assertEqual(values["Recall@2"], 0.5)
        self.assertEqual(values["Recall@3"], 1)
        self.assertEqual(values["MRR@3"], 0.5)
        discount = 1 / math.log2(3)
        self.assertAlmostEqual(values["nDCG@2"], discount / (1 + discount))
        self.assertAlmostEqual(values["nDCG@3"], (discount + 0.5) / (1 + discount))

    def test_no_hits_and_invalid_inputs(self):
        self.assertEqual(set(score([], frozenset({"a"}), (10,)).values()), {0})
        for ranked, relevant in ((["a", "a"], {"a"}), ([], set())):
            with self.assertRaises(ValidationError):
                score(ranked, frozenset(relevant), (10,))

    def test_nearest_rank_latency(self):
        self.assertEqual(latency_ms(list(range(20, 0, -1))), {"p50": 10, "p95": 19})
        with self.assertRaises(ValidationError):
            latency_ms([])
