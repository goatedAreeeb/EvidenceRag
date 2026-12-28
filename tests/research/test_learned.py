import unittest
from dataclasses import replace

from eval.v2_train import fit

from evidencerag.core import ValidationError
from evidencerag.verify.claims import Sentence
from evidencerag.verify.features import FEATURES, Pair
from evidencerag.verify.learned import Ranker


class RankerTests(unittest.TestCase):
    def test_linear_fit(self):
        x = fit([(-2,), (-1,), (1,), (2,)], [0, 0, 1, 1])
        self.assertGreater(x[1], 0)
        with self.assertRaises(ValidationError):
            fit([(0,), (1,)], [0, 0])

    def test_conflict_and_abstention(self):
        zeros = (0.0,) * len(FEATURES)
        model = Ranker((3.0, *zeros), (0.0, 5.0, *zeros[1:]), 0.6)
        s = Sentence("example", 0, 0, 1, "A")
        pairs = [Pair(s, (x, *zeros[1:])) for x in (-1.0, 0.0, 1.0)]
        self.assertEqual(model.select([pairs[1]]), {})
        self.assertEqual(set(model.select(pairs)), {"support", "contradiction"})
        with self.assertRaises(ValidationError):
            replace(model, relevance=(float("nan"), *zeros))
        with self.assertRaises(ValidationError):
            replace(model, threshold=0.0)
