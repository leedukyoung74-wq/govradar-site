"""Shared terminal notice veto; fixture-only, no requests or publication."""
import datetime as dt
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import deadline as D
import feed_tenders as F

class TerminalNoticeGuardTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime.now(dt.timezone.utc)
        day=(self.now+dt.timedelta(days=2)).date().isoformat()
        self.row={"iso":"GM","title":"Synthetic fixture","url":"https://example.invalid/notice",
                  "source":"Fixture","deadline":day,"deadline_at":day+"T12:00:00Z"}
    def test_explicit_terminal_status_vetoes_future_deadline(self):
        for status in ("closed"," CANCELLED ","withdrawn","awarded","active.awarded","active.qualification","active.auction","complete"):
            with self.subTest(status=status):
                row={**self.row,"official_status":status}
                self.assertEqual(D.state(row,self.now),"closed")
                self.assertFalse(D.is_listed_open(row,self.now))
                self.assertEqual(F.valid(row,self.now),"terminal-official-status")
    def test_terminal_rows_never_restored_in_total_failure(self):
        row={**self.row,"official_status":"cancelled"}
        self.assertEqual(F.all_empty_fallback({"fixture":row},self.now,self.now.strftime("%Y-%m-%dT%H:%MZ")),[])
    def test_missing_or_unknown_status_does_not_invent_terminal_status(self):
        for status in (None,"","unknown","Published","active.tendering"):
            row={**self.row,"official_status":status}
            self.assertFalse(D.terminal_status(row))
            self.assertEqual(F.valid(row,self.now),"")
    def test_past_deadline_overrides_open_label(self):
        row={**self.row,"official_status":"active","deadline":"2026-09-01","deadline_at":"2026-09-01"}
        at=dt.datetime(2026,12,17,tzinfo=dt.timezone.utc)
        self.assertEqual(D.state(row,at),"closed")
        self.assertEqual(F.valid(row,at),"closed")
if __name__=="__main__": unittest.main()
