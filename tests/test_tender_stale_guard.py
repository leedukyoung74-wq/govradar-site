import unittest
from datetime import datetime, timezone
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from tender_stale_guard import carry_since, allow_urgent

NOW = datetime(2026, 12, 1, 3, 21, tzinfo=timezone.utc)
STAMP = "2026-12-01T03:21Z"


class StaleGuardTests(unittest.TestCase):
    def test_fresh(self): self.assertEqual(carry_since({}, NOW, STAMP), STAMP)
    def test_stale_missing(self): self.assertIsNone(carry_since({"stale": True}, NOW, STAMP))
    def test_partial_missing(self): self.assertIsNone(carry_since({"verify": "partial"}, NOW, STAMP))
    def test_recent(self): self.assertEqual(carry_since({"stale_since": "2026-11-29T03:22Z"}, NOW, STAMP), "2026-11-29T03:22Z")
    def test_48_hours(self): self.assertIsNone(carry_since({"stale_since": "2026-11-29T03:21Z"}, NOW, STAMP))
    def test_expired(self): self.assertIsNone(carry_since({"stale_since": "2026-11-29T03:20Z"}, NOW, STAMP))
    def test_invalid(self): self.assertIsNone(carry_since({"stale_since": "invalid"}, NOW, STAMP))
    def test_future(self): self.assertIsNone(carry_since({"stale_since": "2026-12-01T03:22Z"}, NOW, STAMP))
    def test_type(self): self.assertIsNone(carry_since({"stale_since": 123}, NOW, STAMP))
    def test_naive(self): self.assertIsNone(carry_since({}, NOW.replace(tzinfo=None), STAMP))
    def test_urgent_fresh(self): self.assertTrue(allow_urgent({"verify": "full"}, True))
    def test_urgent_stale(self): self.assertFalse(allow_urgent({"stale": True}, True))
    def test_urgent_partial(self): self.assertFalse(allow_urgent({"verify": "partial"}, True))
    def test_urgent_date_false(self): self.assertFalse(allow_urgent({"verify": "search"}, False))
    def test_no_mutation(self):
        x = {"stale": True, "stale_since": "2026-11-30T03:21Z", "urgent": True}
        before = dict(x); carry_since(x, NOW, STAMP); allow_urgent(x, True)
        self.assertEqual(x, before)


if __name__ == "__main__": unittest.main()
