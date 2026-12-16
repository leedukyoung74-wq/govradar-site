"""Offline fixtures only; do not download data or activate Canada collector."""
import csv
import datetime as dt
import io
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import canadabuys_review as C

class CanadaReviewTests(unittest.TestCase):
    NOW=dt.datetime(2026,12,16,15,tzinfo=dt.timezone.utc)
    URL="https://canadabuys.canada.ca/en/tender-opportunities/notice/123"
    HEAD=["referenceNumber-numeroReference","title-titre-eng",
          "tenderStatus-appelOffresStatut-eng","tenderClosingDate-appelOffresDateCloture","noticeURL-URLavis-eng"]
    def row(self,sid="A",state="Open",deadline="2026-12-16 11:00",url=None,title="Tender"):
        return [sid,title,state,deadline,url or self.URL]
    def sample(self,rows,head=None):
        s=io.StringIO()
        w=csv.writer(s)
        w.writerow(head or self.HEAD)
        w.writerows(rows)
        return s.getvalue()
    def test_documented_fixed_offset_and_expired(self):
        self.assertEqual(C.documented_deadline("2026-07-01 10:00"),"2026-07-01T10:00:00-05:00")
        self.assertEqual(C.documented_deadline("2026-12-16T10:00:00-0500"),"2026-12-16T10:00:00-05:00")
        result=C.review_csv(self.sample([self.row(),self.row("B",deadline="2026-12-16 10:00")]),self.NOW)
        self.assertEqual([r["sid"] for r in result["items"]],["A"])
        self.assertEqual(result["held_ids"],["B"])
    def test_unknown_date_or_wrong_offset(self):
        for value in ("2026-12-16","2026-12-16T12:00:00-04:00","2026-02-30 12:00","bad"):
            self.assertEqual(C.documented_deadline(value),"")
    def test_terminal_state_does_not_resurrect(self):
        for state in ("Cancelled","Expired","Active","Unknown"):
            result=C.review_csv(self.sample([self.row(state=state),self.row()]),self.NOW)
            self.assertEqual(result["items"],[])
    def test_conflicting_duplicates_held(self):
        self.assertEqual(C.review_csv(self.sample([self.row(),self.row(title="Other")]),self.NOW)["held_ids"],["A"])
        self.assertEqual(len(C.review_csv(self.sample([self.row(),self.row()]),self.NOW)["items"]),1)
    def test_url_and_nonpublication(self):
        result=C.review_csv(self.sample([self.row(url=self.URL+"?key=secret#frag"),self.row("B",url="https://evil.invalid/en/tender-opportunities/notice/123")]),self.NOW)
        self.assertEqual(result["items"][0]["url"],self.URL)
        self.assertEqual(result["held_ids"],["B"])
        self.assertFalse(result["open_verified"])
        self.assertFalse(result["production_import"])
        self.assertTrue(result["review_only"])
        self.assertEqual(result["network_requests"],0)
    def test_current_catalog_status_alias(self):
        headers=list(self.HEAD)
        headers[2]="tenderStatus-tenderStatut-eng"
        result=C.review_csv(self.sample([self.row()],head=headers),self.NOW)
        self.assertEqual([r["sid"] for r in result["items"]],["A"])
        self.assertEqual(result["status_fields_observed"],["tenderstatus-tenderstatut-eng"])
    def test_both_documented_status_fields_must_agree(self):
        headers=self.HEAD+["tenderStatus-tenderStatut-eng"]
        for states in (("Open","Cancelled"),("Expired","Open"),("Open","")):
            result=C.review_csv(self.sample([self.row(state=states[0])+[states[1]]],head=headers),self.NOW)
            self.assertEqual(result["items"],[])
            self.assertEqual(result["held_ids"],["A"])
        result=C.review_csv(self.sample([self.row()+["OPEN"]],head=headers),self.NOW)
        self.assertEqual(len(result["items"]),1)
    def test_no_documented_status_field_rejects_schema(self):
        headers=list(self.HEAD)
        headers[2]="status"
        with self.assertRaises(ValueError):
            C.review_csv(self.sample([self.row()],head=headers),self.NOW)
    def test_bad_schema_rejected(self):
        with self.assertRaises(ValueError):
            C.review_csv(self.sample([self.row()],head=self.HEAD[:-1]),self.NOW)
        with self.assertRaises(ValueError):
            C.review_csv(self.sample([self.row()],head=self.HEAD+[self.HEAD[0].upper()]),self.NOW)

if __name__=="__main__":
    unittest.main()
