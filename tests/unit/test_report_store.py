import unittest
from unittest.mock import patch

from evidencerag.api.reports import Reports


class StoreTests(unittest.TestCase):
    def test_session_deadline_and_capacity(self):
        store = Reports(2, 10)
        with patch("evidencerag.api.reports.monotonic", return_value=5) as clock:
            store.put("a", "report", "hash", b"first")
            store.put("b", "report", "hash", b"second")
            self.assertEqual(store.repeat("a", "hash"), b"first")
            self.assertIsNone(store.repeat("a", "other"))
            self.assertIsNone(store.get("c", "report"))
            clock.return_value = 14
            store.put("a", "r2", "q2", b"third")
            self.assertIsNone(store.repeat("b", "hash"))
            self.assertEqual(store.repeat("a", "hash"), b"first")
            clock.return_value = 15
            self.assertIsNone(store.get("a", "report"))
            self.assertIsNone(store.repeat("a", "hash"))
            self.assertEqual(store.get("a", "r2"), b"third")
