import unittest
from dataclasses import replace

import numpy as np

from evidencerag.core import ValidationError
from evidencerag.index.bm25 import Hit
from evidencerag.index.dense import Settings
from evidencerag.ingest.manifest import load_dataset
from evidencerag.retrieval.engine import STRATEGIES, Engine, fuse


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine(load_dataset("fixture"))

    def test_rrf_rank_and_rejection(self):
        a, b = Hit("a", "sa", 1), Hit("b", "sb", 99)
        result = fuse([a, b], [b], 60, 2)
        self.assertEqual(result[0].document_id, "b")
        self.assertAlmostEqual(result[0].score, 1 / 61 + 1 / 62)
        for left, right in (([a, a], []), ([a], [Hit("a", "foreign", 1)])):
            with self.assertRaises(ValidationError):
                fuse(left, right, 60, 2)

    def test_joint_scores_and_rebuild(self):
        q = "rain falling near the coast"
        stages, times = self.engine.stages(q)
        self.assertEqual(tuple(stages), STRATEGIES)
        self.assertGreater(times["reranked"], times["hybrid"])
        self.assertEqual(
            {h.span_id for h in stages["hybrid"]}, {h.span_id for h in stages["reranked"]}
        )
        self.assertEqual(stages["reranked"][0].document_id, "101")
        same = Engine(load_dataset("fixture"))
        self.assertEqual(same.stages(q)[0], stages)
        self.assertEqual(same.dense.matrix.shape, (6, 384))
        self.assertTrue(np.allclose(np.linalg.norm(same.dense.matrix, axis=1), 1))
        self.assertEqual(same.dense.matrix_sha256, self.engine.dense.matrix_sha256)

    def test_scope_and_budget(self):
        for name, k in (("dense", 21), ("hybrid", 0), ("bogus", 2)):
            with self.assertRaises(ValidationError):
                self.engine.search("snow", name, k)
        with self.assertRaises(ValidationError):
            self.engine.rerank("wind", [Hit("x", "unknown", 1)])
        with self.assertRaises(ValidationError):
            replace(Settings.load(), pair_tokens=32)
        self.assertEqual(len(self.engine.search("storm " * 200, "reranked", 2)), 2)

    def test_only_requested_stage_executes(self):
        self.assertEqual(set(self.engine.stages("wind", stop="dense")[0]), {"dense"})
        self.assertEqual(set(self.engine.stages("wind", stop="bm25")[0]), {"bm25"})
