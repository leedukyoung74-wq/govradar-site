"""Offline regression: capped carry checks must rotate across notices."""
import datetime as dt
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import feed_tenders as FT

class TenderVerificationRotation(unittest.TestCase):
    def test_rotation_preserves_last_real_verification(self):
        source = "UK Contracts Finder"
        prior = "2026-11-30T04:00Z"
        prev = {str(i): {"source": source, "sid": str(i), "url": str(i),
                         "title": "Tender " + str(i), "last_verified_at": prior}
                for i in range(3)}
        calls = []
        def lookup(item):
            calls.append(item["sid"])
            return None
        with patch("deadline.is_open", return_value=True):
            now = dt.datetime(2026, 12, 1, 4, tzinfo=dt.timezone.utc)
            for hour in range(3):
                instant = now + dt.timedelta(hours=hour)
                stamp = instant.strftime("%Y-%m-%dT%H:%MZ")
                rows, counts = FT.carry(source, [], "SUCCESS", prev, instant,
                                        stamp, lookup, [1])
                self.assertEqual(counts["verify_lookups"], 1)
                self.assertEqual(len(rows), 3)
                self.assertTrue(all(x["stale"] and x["verify"] == "partial" for x in rows))
                self.assertTrue(all(x["last_verified_at"] == prior for x in rows))
                prev = {x["url"]: x for x in rows}
        self.assertEqual(calls, ["0", "1", "2"])

    def test_malformed_attempt_does_not_hide_older_notice(self):
        self.assertLess(
            FT.verification_order({"sid": "2", "last_verify_attempt_at": "invalid"}),
            FT.verification_order({"sid": "1", "last_verified_at": "2026-12-01T04:00Z"}),
        )

    def test_malformed_lookup_preserves_stale_not_verified(self):
        now = dt.datetime(2026, 12, 1, 4, tzinfo=dt.timezone.utc)
        stamp = "2026-12-01T04:00Z"
        prior = "2026-11-30T04:00Z"
        source = "UK Contracts Finder"
        item = {"source": source, "sid": "x", "url": "https://example.org/x",
                "title": "Fixture tender", "deadline": "2026-12-03",
                "last_verified_at": prior}
        base = {"ok": True, "status": "ACTIVE", "title": item["title"], "timed": True}
        for response in (["unexpected"], base, dict(base, deadline_at=None),
                         dict(base, deadline_at=123),
                         dict(base, deadline_at="2026-12-03T99:00:00Z"),
                         dict(base, deadline_at="2026-12-03")):
            with self.subTest(response=response):
                rows, counts = FT.carry(source, [], "SUCCESS", {"x": item},
                                        now, stamp, lambda _: response, [1])
                self.assertEqual(len(rows), 1)
                self.assertTrue(rows[0]["stale"])
                self.assertFalse(rows[0]["urgent"])
                self.assertEqual(rows[0]["last_verified_at"], prior)
                self.assertEqual(counts["carried_verified"], 0)
                self.assertEqual(counts["dropped_closed"], 0)

    def test_real_closed_official_deadline_is_not_carried(self):
        now = dt.datetime(2026, 12, 1, 4, tzinfo=dt.timezone.utc)
        source = "UK Contracts Finder"
        item = {"source": source, "sid": "x", "url": "https://example.org/x",
                "title": "Fixture tender", "deadline": "2026-12-03"}
        response = {"ok": True, "status": "ACTIVE", "title": item["title"],
                    "timed": True, "deadline_at": "2026-12-01T03:00:00Z"}
        rows, counts = FT.carry(source, [], "SUCCESS", {"x": item}, now,
                                "2026-12-01T04:00Z", lambda _: response, [1])
        self.assertEqual(rows, [])
        self.assertEqual(counts["dropped_closed"], 1)

class SourceCoverageTests(unittest.TestCase):
    def test_dapa_bounded_historical_sample_is_partial(self):
        import feed_more as FM
        xml = "<response><body><totalCount>1001</totalCount><items><item><seqn>1</seqn><bidTo>2019-04-09</bidTo></item></items></body></response>"
        def get(source, *args, **kwargs):
            FM.stat(source)["requests"] += 1
            return xml
        with patch.object(FM, "STATS", {}), patch.object(FM, "_get", get), patch.dict(os.environ, {"DAPA_KEY": "fixture-only"}):
            self.assertEqual(FM.dapa(), [])
            st = FM.stat("DAPA (Korea)")
            self.assertEqual(st["requests"], 2)
            self.assertEqual(st["data_freshness"], "HISTORICAL_SAMPLE")
            self.assertTrue(st["coverage_partial"])
            self.assertEqual(FT.classify_state(st), "PARTIAL")

    def test_sam_selection_cap_is_partial_even_when_page_complete(self):
        import json
        import feed_more as FM
        date = (dt.date.today() + dt.timedelta(days=7)).isoformat()
        rows = [{"noticeId": str(i), "title": "Fixture tender " + str(i),
                 "active": "Yes", "responseDeadLine": date,
                 "uiLink": "https://sam.gov/opp/" + str(i)} for i in range(81)]
        def get(source, *args, **kwargs):
            FM.stat(source)["requests"] += 1
            return json.dumps({"totalRecords": len(rows), "opportunitiesData": rows})
        with patch.object(FM, "STATS", {}), patch.object(FM, "_get", get), patch.dict(os.environ, {"SAM_KEY": "fixture-only"}):
            self.assertEqual(len(FM.sam()), 80)
            st = FM.stat("SAM.gov (US)")
            self.assertEqual(st["requests"], 1)
            self.assertTrue(st["coverage_partial"])
            self.assertEqual(st["filtered"]["source-cap"], 1)
            self.assertEqual(FT.classify_state(st), "PARTIAL")

    def test_invalid_clock_or_offset_is_not_open(self):
        import feed_more as FM
        for raw in ("2026-12-03T99:00:00Z", "2026-12-03T99:00:00",
                    "2026-12-03T12:00:00+24:00", "2026-12-03T12:00:00+01:99",
                    "2026-12-03T12:00:99Z"):
            with self.subTest(raw=raw):
                self.assertEqual(FM.parse_deadline(raw), (None, None))
        self.assertEqual(FM.parse_deadline("2026-12-03T12:30:00")[0], dt.date(2026, 12, 3))
        self.assertIsNotNone(FM.parse_deadline("2026-12-03T12:30:00Z")[1])

if __name__ == "__main__":
    unittest.main()
