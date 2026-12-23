"""Offline PhilGEPS review contract; synthetic data, no HTTP."""
import datetime as dt
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import philgeps_modernized_review as P
class PhilgepsReviewTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,17,tzinfo=dt.timezone.utc)
        self.row={"notice_id":"123456","title":"Synthetic fixture",
                  "buyer":"Fixture procuring entity","closing_label":"21-Jan-2027 01:00 PM",
                  "url":"https://philgeps.gov.ph/Indexes/viewLiveTenderDetails/123456"}
        self.detail={**self.row,"status":"Published"}
    def result(self,**changes):
        return P.review_pair(self.row,{**self.detail,**changes},self.now)
    def test_same_pair_still_held(self):
        r=self.result()
        self.assertEqual(r["reason"],"CLOCK_LOT_STATUS_AND_REUSE_UNVERIFIED")
        self.assertFalse(r["open_verified"])
        self.assertFalse(r["production_import"])
    def test_mismatched_notice_rejected(self):
        self.assertEqual(self.result(notice_id="456")["reason"],"LIST_DETAIL_MISMATCH")
    def test_noncanonical_links_rejected(self):
        for url in (self.row["url"]+"?id=1",self.row["url"]+"#x",
                    "https://philgeps.gov.ph.example.org/Indexes/viewLiveTenderDetails/123456",
                    "https://philgeps.ebizolution.net/Indexes/viewLiveTenderDetails/123456"):
            self.assertEqual(self.result(url=url)["reason"],"INVALID_CANONICAL_NOTICE")
    def test_status_rejected(self):
        self.assertEqual(self.result(status="Cancelled")["reason"],"NOTICE_STATUS_NOT_PUBLISHED")
    def test_past_date_rejected(self):
        self.row["closing_label"]="16-Dec-2026 01:00 PM"
        self.assertEqual(self.result(closing_label=self.row["closing_label"])["reason"],"PAST_LOCAL_CALENDAR_DATE")
    def test_archives_never_live(self):
        p=P.route_plan()
        self.assertTrue(p["historical_not_live"])
        self.assertFalse(p["production_import"])
        self.assertFalse(p["official_live_api_verified"])
if __name__=="__main__":unittest.main()
