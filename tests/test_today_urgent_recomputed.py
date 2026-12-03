"""KST report-day urgency must not reuse historical snapshot urgency flags."""
import datetime as dt
import sys
import tempfile
import json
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


class TodayInputSafetyTests(unittest.TestCase):
    def test_missing_or_invalid_snapshot(self):
        for data in ({}, {"items":None}, {"items":[None]}, {"items":[]},
                     {"items":[],"count":1}, {"items":[],"count":False}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                F.tender_snapshot(data)

    def test_valid_zero_snapshot(self):
        items, meta = F.tender_snapshot({"items":[],"count":0})
        self.assertEqual(items, [])
        self.assertEqual(meta["source_count"],0)
        self.assertEqual(meta["freshness"],"UNKNOWN")

    def test_source_age_not_refresh_date(self):
        with patch.object(F,"NOW",NOW):
            _,meta=F.tender_snapshot({"items":[tender("2026-12-05")],"count":1,
                                       "updated":"2026-12-02T00:00Z"})
            self.assertEqual(meta["age_seconds"],86400)
            self.assertEqual(meta["source_updated"],"2026-12-02T00:00Z")
            _,future=F.tender_snapshot({"items":[],"count":0,"updated":"2026-12-04T00:00Z"})
            self.assertIsNone(future["age_seconds"])

    def test_missing_input_preserves_last_report(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"feeds/today.json"
            target.parent.mkdir()
            target.write_text('{"last_valid":true}',encoding="utf8")
            with patch.object(F,"D",folder):
                with self.assertRaises(ValueError): F.write_today()
            self.assertEqual(target.read_text(encoding="utf8"),'{"last_valid":true}')

    def test_failed_serialization_preserves_last_report(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"feeds/today.json"
            target.parent.mkdir()
            target.write_text('{"last_valid":true}',encoding="utf8")
            with patch.object(F,"D",folder),patch.object(F,"build",return_value={"bad":float("nan")}):
                with self.assertRaises(ValueError): F.write_today()
            self.assertEqual(target.read_text(encoding="utf8"),'{"last_valid":true}')
            self.assertEqual(list(target.parent.iterdir()),[target])

    def test_atomic_write_and_hazard_status(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"feeds/today.json"
            target.parent.mkdir()
            (target.parent/"tenders.json").write_text(json.dumps({"items":[],"count":0,"updated":"2026-12-02T00:00Z"}))
            hz=Path(folder)/"hz"
            hz.mkdir()
            (hz/"official.json").write_text(json.dumps({"sources":{"eonet":{"ok":False,"last_ok":"2026-12-01T22:53","err":"HTTPError","http_status":503,"n":4}}}))
            with patch.object(F,"D",folder),patch.object(F,"NOW",NOW):
                report=F.write_today()
            self.assertEqual(json.loads(target.read_text(encoding="utf8")),report)
            self.assertEqual(report["tender_snapshot"]["age_seconds"],86400)
            self.assertEqual(report["src"][0]["state"],"ERROR")
            self.assertEqual(report["src"][0]["http_status"],503)
            self.assertEqual(report["src"][0]["last_ok"],"2026-12-01T22:53")


class HazardFreshnessTests(unittest.TestCase):
    def test_recent_rows_require_success_and_fresh_source(self):
        row={"date":"2026-12-02","k":"wildfire","t":"fixture"}
        sources={"eonet":{"ok":False,"last_ok":"2026-12-02T09:00"},
                 "gdacs":{"ok":True,"last_ok":"2026-11-30T08:00"},
                 "who":{"ok":True,"last_ok":"2026-12-03T08:00"},
                 "cneos":{"ok":True,"last_ok":"2026-12-03T08:00"}}
        items={key:[row] for key in (*sources,"unknown")}
        with patch.object(F,"NOW",NOW):
            alerts,excluded=F.recent_hazard_alerts({"sources":sources,"items":items})
        self.assertEqual(alerts,[row])
        self.assertEqual(excluded,4)

    def test_usgs_legacy_tsunami_flag_not_warning(self):
        row={"date":"2026-12-03","k":"tsunami","t":"M5.2 fixture"}
        off={"sources":{"usgs":{"ok":True,"last_ok":"2026-12-03T09:00"}},
             "items":{"usgs":[row]}}
        with patch.object(F,"NOW",NOW):
            alerts,excluded=F.recent_hazard_alerts(off)
        self.assertEqual(excluded,0)
        self.assertEqual(alerts[0]["k"],"quake")
        self.assertTrue(alerts[0]["tsu_flag_review"])
        self.assertEqual(row["k"],"tsunami")

    def test_bad_or_future_last_ok_is_not_fresh(self):
        with patch.object(F,"NOW",NOW):
            for stamp in ("invalid","2026-12-03T09:01",None):
                self.assertIsNone(F.hazard_source_age({"last_ok":stamp}))
            self.assertEqual(F.hazard_source_age({"last_ok":"2026-12-03T08:00"}),3600)

    def test_future_events_and_missing_date_excluded(self):
        off={"sources":{"who":{"ok":True,"last_ok":"2026-12-03T08:00"}},
             "items":{"who":[{"date":"2026-12-04"},{"date":None},{"date":"2026-11-29"}]}}
        with patch.object(F,"NOW",NOW):
            self.assertEqual(F.recent_hazard_alerts(off),([],0))


if __name__ == "__main__":
    unittest.main()
