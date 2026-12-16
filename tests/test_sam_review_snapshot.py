"""SAM candidate evidence must never become a second public catalogue."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import datetime as dt
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import feed_more as FM

class SAMReviewSnapshotTests(unittest.TestCase):
    def row(self, sid="A", url="https://sam.gov/opp/A/view?api_key=secret#secret"):
        return {"sid":sid,"title":"Public bid","buyer":"Agency","deadline_at":"2027-01-01",
                "url":url,"api_key":"secret","contactEmail":"private@example.invalid","active":True}

    def test_allowlist_and_review_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"review.json"
            count=FM.write_sam_review_snapshot(str(p),[self.row(),self.row("B","https://evil.invalid/"),self.row("C","https://name:secret@sam.gov/opp/C/view")],
                    checked_at="2026-12-16T12:00:00+00:00",offsets=[0,3,4],reported_total=7096)
            raw=p.read_text(encoding="utf8")
            j=json.loads(raw)
            self.assertEqual(count,1)
            self.assertEqual(j["count"],1)
            self.assertTrue(j["review_only"])
            self.assertFalse(j["production_import"])
            self.assertFalse(j["open_verified"])
            self.assertEqual(j["items"][0]["url"],"https://sam.gov/opp/A/view")
            self.assertNotIn("secret",raw)
            self.assertNotIn("contactEmail",raw)

    def test_bounded_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"review.json"
            self.assertEqual(FM.write_sam_review_snapshot(str(p),[self.row(str(i)) for i in range(3100)],checked_at="x",offsets=[0],reported_total=3100),3000)

    def test_collector_keeps_public_cap_and_saves_full_eligible_sample(self):
        FM.STATS.clear()
        self.addCleanup(FM.STATS.clear)
        future=(FM.TODAY+dt.timedelta(days=20)).isoformat()
        records=[{"noticeId":str(i),"active":"Yes","title":"Bid","responseDeadLine":future,"uiLink":"https://sam.gov/opp/"+str(i)+"/view"} for i in range(100)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"review.json"
            with patch.dict(os.environ,{"SAM_KEY":"fixture-only","WMM_SAM_REVIEW_SNAPSHOT":str(p)}),patch.object(FM,"_get",return_value=json.dumps({"totalRecords":100,"opportunitiesData":records})):
                published=FM.sam()
            self.assertEqual(len(published),80)
            self.assertEqual(json.loads(p.read_text())["count"],100)
            self.assertTrue(FM.stat("SAM.gov (US)")["coverage_partial"])
            self.assertEqual(FM.stat("SAM.gov (US)")["review_snapshot_state"],"WRITTEN_REVIEW_ONLY")

    def test_failed_write_does_not_fake_evidence(self):
        FM.STATS.clear()
        self.addCleanup(FM.STATS.clear)
        with patch.dict(os.environ,{"SAM_KEY":"fixture-only","WMM_SAM_REVIEW_SNAPSHOT":"/nonexistent-test-directory/review.json"}),patch.object(FM,"_get",return_value='{"totalRecords":0,"opportunitiesData":[]}'):
            self.assertEqual(FM.sam(),[])
        st=FM.stat("SAM.gov (US)")
        self.assertEqual(st["review_snapshot_state"],"ERROR")
        self.assertTrue(st["coverage_partial"])

if __name__=="__main__":
    unittest.main()
