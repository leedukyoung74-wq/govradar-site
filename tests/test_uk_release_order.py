"""Regression: older FTS eligible releases must not replace newer revisions."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import feed_more as FM

class UKReleaseOrderTests(unittest.TestCase):
    def setUp(self):
        FM.STATS.clear()
        self.addCleanup(FM.STATS.clear)

    def record(self, date, est="3000000"):
        return {"sid":"ocds-h6vhtk-test", "release_date":date, "est":est}

    def test_historical_shard_after_recent(self):
        new = self.record("2026-12-16T10:00:00Z", "5000000")
        old = self.record("2026-12-10T10:00:00Z")
        with patch.object(FM,"_ocds",side_effect=[[new],[old]]):
            self.assertEqual(FM.uk(),[new])

    def test_reverse_order(self):
        new = self.record("2026-12-16T10:00:00Z", "5000000")
        old = self.record("2026-12-10T10:00:00Z")
        self.assertEqual(FM.uk_latest_eligible([old,new]),[new])

    def test_compare_offsets_not_strings(self):
        new = self.record("2026-12-16T10:00:00Z","5000000")
        old = self.record("2026-12-16T11:00:00+02:00")
        self.assertEqual(FM.uk_latest_eligible([new,old]),[new])

    def test_ambiguous_missing_timestamp(self):
        self.assertEqual(FM.uk_latest_eligible([self.record(""),self.record("2026-12-16T10:00:00Z","5000000")]),[])
        self.assertEqual(FM.stat("UK Find a Tender")["filtered"]["release-order-unverified"],1)

    def test_same_instant_conflicting_content(self):
        self.assertEqual(FM.uk_latest_eligible([self.record("2026-12-16T10:00:00Z"),self.record("2026-12-16T11:00:00+01:00","5000000")]),[])

    def test_identical_duplicate_is_preserved(self):
        item=self.record("")
        self.assertEqual(FM.uk_latest_eligible([item,dict(item)]),[item])

    def test_missing_identity(self):
        self.assertEqual(FM.uk_latest_eligible([{"sid":"","release_date":"2026-12-16T10:00:00Z"}]),[])

if __name__ == "__main__":
    unittest.main()
