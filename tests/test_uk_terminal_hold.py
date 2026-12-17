"""Same-run FTS terminal observations hold old releases and prior carry."""
import datetime as dt
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import feed_more as FM
import feed_tenders as FT

SOURCE = "UK Find a Tender"
class UKTerminalHoldTests(unittest.TestCase):
    def setUp(self):
        FM.STATS.clear()
        self.addCleanup(FM.STATS.clear)

    def active(self, sid="ocds-h6vhtk-a"):
        return {"ocid":sid, "id":"000001-2026", "date":"2026-12-10T10:00:00Z",
                "tender":{"status":"active","title":"Works",
                          "tenderPeriod":{"endDate":(FM.TODAY+dt.timedelta(days=20)).isoformat()+"T12:00:00Z"},
                          "value":{"amount":5000000,"currency":"GBP"}}}

    def scan(self, batches):
        def fake(source,url,mk,**kwargs):
            return [item for row in next(batches) if (item:=mk(row)) is not None]
        with patch.object(FM, "_ocds", side_effect=fake):
            return FM.uk()

    def test_terminal_before_eligibility_filter(self):
        for status in ("cancelled","complete","unsuccessful","withdrawn"):
            with self.subTest(status=status):
                FM.STATS.clear()
                terminal={"ocid":"ocds-h6vhtk-a","tender":{"status":status}}
                self.assertEqual(self.scan(iter([[terminal],[self.active()]])),[])
                self.assertEqual(FM.stat(SOURCE)["observed_terminal_ids"],["ocds-h6vhtk-a"])

    def test_cancellation_tag_without_tender_block(self):
        event={"ocid":"ocds-h6vhtk-a","tag":["tenderCancellation"]}
        self.assertEqual(self.scan(iter([[self.active()],[event]])),[])

    def test_other_id_and_award_cancellation_not_blocked(self):
        event={"ocid":"ocds-h6vhtk-b","tender":{"status":"cancelled"}}
        award={"ocid":"ocds-h6vhtk-a","tag":["awardCancellation"]}
        self.assertEqual(len(self.scan(iter([[event,award],[self.active()]]))),1)

    def test_carry_filters_only_matching_source_and_id(self):
        prev={"one":{"source":SOURCE,"sid":"A"},
              "two":{"source":SOURCE,"sid":"B"},
              "three":{"source":"World Bank","sid":"A"}}
        self.assertEqual(set(FT.exclude_uk_terminal_carry(prev,{"A"})),{"two","three"})
        self.assertEqual(len(prev),3)

    def test_missing_identity_does_not_block_other_record(self):
        event={"tender":{"status":"cancelled"}}
        self.assertEqual(len(self.scan(iter([[event],[self.active()]]))),1)

if __name__ == "__main__":
    unittest.main()
