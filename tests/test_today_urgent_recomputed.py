"""KST report-day urgency must not reuse historical snapshot urgency flags."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import feed_today as F

KST = dt.timezone(dt.timedelta(hours=9))
REPORT_DAY = dt.date(2026, 12, 3)
NOW = dt.datetime(2026, 12, 3, 0, 0, tzinfo=dt.timezone.utc)


def tender(deadline, *, urgent=False, stale=False, verify="search"):
    return {
        "iso": "KR", "title": "Example", "buyer": "Agency",
        "deadline": deadline, "deadline_at": deadline, "url": "https://example.org/notice",
        "source": "Source", "sec": ["other"], "urgent": urgent, "stale": stale,
        "verify": verify, "added": "2026-12-01",
    }


class KSTUrgencyRecomputeTests(unittest.TestCase):
    def test_today_d2_is_urgent_even_if_yesterday_snapshot_said_false(self):
        self.assertTrue(F.is_urgent_for_report(tender("2026-12-05", urgent=False), REPORT_DAY))

    def test_yesterday_d0_is_no_longer_urgent_even_if_stored_true(self):
        self.assertFalse(F.is_urgent_for_report(tender("2026-12-02", urgent=True), REPORT_DAY))

    def test_future_d3_is_not_urgent_even_if_stored_true(self):
        self.assertFalse(F.is_urgent_for_report(tender("2026-12-06", urgent=True), REPORT_DAY))

    def test_stale_and_partial_never_count_as_urgent(self):
        self.assertFalse(F.is_urgent_for_report(tender("2026-12-03", urgent=True, stale=True), REPORT_DAY))
        self.assertFalse(F.is_urgent_for_report(tender("2026-12-03", urgent=True, verify="partial"), REPORT_DAY))

    def test_bad_deadline_is_not_urgent(self):
        self.assertFalse(F.is_urgent_for_report(tender("invalid", urgent=True), REPORT_DAY))
        self.assertFalse(F.is_urgent_for_report(tender(None, urgent=True), REPORT_DAY))

    def test_build_recalculates_from_report_day_not_snapshot_flag(self):
        items = [
            tender("2026-12-02", urgent=True),  # expired by KST date
            tender("2026-12-05", urgent=False), # newly D-2 now
            tender("2026-12-06", urgent=True),  # too far
            tender("2026-12-04", urgent=True, stale=True),
            tender("2026-12-03", urgent=True, verify="partial"),
        ]

        def data(name):
            if name == "feeds/tenders.json":
                return {"items": items}
            return {}

        with patch.object(F, "NOW", NOW), patch.object(F, "load", side_effect=data):
            out = F.build()
        self.assertEqual(out["date"], REPORT_DAY.isoformat())
        self.assertEqual(out["n"]["urgent"], 1)
        self.assertEqual(len(out["urgent"]), 1)
        self.assertEqual(out["urgent"][0]["dl"], "2026-12-05")

    def test_function_ignores_stored_urgent_attribute(self):
        item = tender("2026-12-04", urgent=True)
        a = F.is_urgent_for_report(item, REPORT_DAY)
        item["urgent"] = False
        b = F.is_urgent_for_report(item, REPORT_DAY)
        self.assertTrue(a)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
