"""World Bank borrower-local deadline uncertainty safeguards (offline tests)."""
import datetime
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tender_deadline_review as DR
import feed_tenders as FT


def notice(source="World Bank", deadline="2026-12-01", at="2026-12-01T10:30", **extra):
    return dict(source=source, deadline=deadline, deadline_at=at,
                iso="TZ", title="Official source notice", buyer="Ministry",
                url="https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00481630",
                added="2026-12-02", verify="search", last_verified_at="2026-12-02T05:42Z",
                **extra)


class WorldBankReviewClassificationTests(unittest.TestCase):
    DATE = datetime.date(2026, 12, 2)

    def test_past_kst_date_with_local_clock_is_review_not_open(self):
        self.assertTrue(DR.needs_deadline_review(notice(), self.DATE))

    def test_date_only_world_bank_is_review(self):
        self.assertTrue(DR.needs_deadline_review(notice(at="2026-12-01"), self.DATE))

    def test_today_or_future_deadline_stays_eligible(self):
        for at in ("2026-12-02T10:30", "2026-12-08T10:30", "2026-12-08"):
            with self.subTest(at=at):
                self.assertFalse(DR.needs_deadline_review(notice(
                    deadline=at[:10], at=at), self.DATE))

    def test_explicit_timezone_is_not_assumed_missing(self):
        for at in ("2026-12-01T10:30Z", "2026-12-01T10:30+03:00",
                   "2026-12-01T10:30-05:00"):
            with self.subTest(at=at):
                self.assertFalse(DR.needs_deadline_review(notice(at=at), self.DATE))

    def test_other_agencies_remain_unchanged(self):
        for source in ("SAM.gov (US)", "EU TED", "UK Find a Tender"):
            self.assertFalse(DR.needs_deadline_review(notice(source=source), self.DATE))

    def test_invalid_deadline_is_not_reclassified(self):
        self.assertFalse(DR.needs_deadline_review(
            notice(deadline="2026-02-31", at="2026-02-31T10:30"), self.DATE))

    def test_partition_does_not_mutate_source_and_preserves_original_link(self):
        wb = notice(urgent=True)
        later = notice(deadline="2026-12-09", at="2026-12-09T10:30")
        copies = json.dumps([wb, later], sort_keys=True)
        eligible, review = DR.split_deadline_review([wb, later], self.DATE)
        self.assertEqual(json.dumps([wb, later], sort_keys=True), copies)
        self.assertEqual(len(eligible), 1)
        self.assertEqual(len(review), 1)
        self.assertEqual(review[0]["url"], wb["url"])
        self.assertEqual(review[0]["verify"], "search")
        self.assertTrue(review[0]["deadline_zone_unverified"])
        self.assertEqual(review[0]["open_status"], "LOCAL_DEADLINE_REVIEW")
        self.assertFalse(review[0]["urgent"])

    def test_fifteen_past_wb_notices_are_kept_separately(self):
        samples = [dict(notice(), url=f"https://projects.worldbank.org/notice/{i}")
                   for i in range(15)]
        active, review = DR.split_deadline_review(samples, self.DATE)
        self.assertEqual(len(active), 0)
        self.assertEqual(len(review), 15)
        self.assertEqual(len({r["url"] for r in review}), 15)


class FeedPublicationGuardTests(unittest.TestCase):
    def test_feed_public_counts_exclude_uncertain_but_keep_evidence(self):
        import feed_more as FM
        import verify_samples as VS  # noqa: F401
        with tempfile.TemporaryDirectory() as tmp:
            file = pathlib.Path(tmp) / "feeds" / "tenders.json"
            sources = ("World Bank", "EU TED", "UK Find a Tender",
                       "UK Contracts Finder", "Prozorro (Ukraine)",
                       "DAPA (Korea)", "SAM.gov (US)")
            today = datetime.date(2026, 12, 2)
            uncertain = notice()
            confirmed = notice(deadline="2026-12-09", at="2026-12-09T10:30")
            confirmed["url"] += "-future"
            all_notices = [uncertain, confirmed]
            counts = {name: {"kept": 2 if name == "World Bank" else 0}
                      for name in sources}
            stats = {}
            def stat(name):
                return stats.setdefault(name, {"requests": 1, "failed": 0, "raw": 1,
                                               "filtered": 0, "notes": []})
            def stub_source(name):
                def stub():
                    return []
                stub.__name__ = name
                return stub
            fallback = ["ted", "uk", "ukcf", "prozorro", "dapa", "sam"]
            replacements = [patch.object(FM, key, stub_source(key)) for key in fallback]
            for p in replacements:
                p.start()
            try:
                with patch.object(FT, "OUT", str(file)), \
                     patch.object(FT, "REPORT_DATE", today), \
                     patch.object(FT, "worldbank", stub_source("worldbank")), \
                     patch.object(FT, "merge", return_value=(all_notices, counts)), \
                     patch.object(FT, "carry", return_value=([], {"carried_verified": 0,
                                                                 "carried_stale": 0})), \
                     patch.object(FT, "source_answered", return_value=True), \
                     patch.object(FM, "stat", side_effect=stat), \
                     patch.object(FT, "classify", return_value=[]):
                    FT.main()
            finally:
                for p in reversed(replacements):
                    p.stop()
            data = json.loads(file.read_text(encoding="utf-8"))
            self.assertEqual(data["count"], 1)
            self.assertEqual(data["eligible_count"], 1)
            self.assertEqual(data["raw_eligible_count"], 2)
            self.assertEqual(data["deadline_review_count"], 1)
            self.assertEqual(len(data["items"]), 1)
            self.assertEqual(data["items"][0]["deadline"], "2026-12-09")
            self.assertEqual(data["deadline_review"][0]["url"], uncertain["url"])
            self.assertFalse(data["deadline_review"][0]["urgent"])
            health = json.loads((file.parent / "sources_status.json").read_text(encoding="utf-8"))
            self.assertEqual(health["World Bank"]["deadline_review_count"], 1)
            self.assertEqual(health["World Bank"]["eligible_after_deadline_review"], 1)
            self.assertEqual(health["World Bank"]["omitted_by_publish_cap"], 0)


if __name__ == "__main__":
    unittest.main()
