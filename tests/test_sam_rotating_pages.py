"""SAM bounded rotation; no network or API credentials."""
import datetime as dt
import json
import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import feed_more as FM

SOURCE="SAM.gov (US)"

class SAMRotationTests(unittest.TestCase):
    def setUp(self):
        FM.STATS.clear()
        self.addCleanup(FM.STATS.clear)

    def test_small_results_keep_sequential_pages(self):
        for total, expected in ((0,[0]),(1000,[0]),(1001,[0,1]),(3000,[0,1,2])):
            self.assertEqual(FM.sam_page_plan(total,dt.date(2026,12,16)),expected)

    def test_rotating_tail_covers_static_eight_pages(self):
        seen=set()
        for i in range(7):
            offsets=FM.sam_page_plan(7096,dt.date(2026,12,16)+dt.timedelta(days=i))
            self.assertEqual(offsets[0],0)
            self.assertEqual(len(set(offsets)),3)
            self.assertTrue(all(0<=x<8 for x in offsets))
            seen.update(offsets)
        self.assertEqual(seen,set(range(8)))

    def test_missing_or_invalid_total_no_guess(self):
        for bad in (None,-1,True,"unknown",1.5):
            self.assertEqual(FM.sam_page_plan(bad,dt.date(2026,12,16)),[0])

    def test_real_collector_uses_planned_offsets_and_stays_partial(self):
        calls=[]
        def fake(source,url,**kwargs):
            p=int(parse_qs(urlsplit(url).query)["offset"][0])
            calls.append(p)
            return json.dumps({"totalRecords":7096,
                "opportunitiesData":[{"active":"No"}]*min(1000,7096-p*1000)})
        with patch.dict(os.environ,{"SAM_KEY":"fixture-only"}),patch.object(FM,"_get",side_effect=fake):
            FM.sam()
        st=FM.stat(SOURCE)
        self.assertEqual(calls,FM.sam_page_plan(7096,FM.TODAY))
        self.assertEqual(len(calls),3)
        self.assertEqual(st["page_offsets_scanned"],calls)
        self.assertTrue(st["coverage_partial"])

    def test_unknown_total_does_not_claim_complete(self):
        with patch.dict(os.environ,{"SAM_KEY":"fixture-only"}),patch.object(FM,"_get",return_value='{"opportunitiesData":[]}') as get:
            FM.sam()
        self.assertEqual(get.call_count,1)
        self.assertTrue(FM.stat(SOURCE)["coverage_partial"])

    def test_changed_total_does_not_claim_complete(self):
        pages=[{"totalRecords":1001,"opportunitiesData":[{"active":"No"}]*1000},
               {"totalRecords":1002,"opportunitiesData":[{"active":"No"}]*2}]
        with patch.dict(os.environ,{"SAM_KEY":"fixture-only"}),patch.object(FM,"_get",side_effect=[json.dumps(x) for x in pages]):
            FM.sam()
        self.assertFalse(FM.stat(SOURCE)["total_records_consistent"])
        self.assertTrue(FM.stat(SOURCE)["coverage_partial"])

if __name__=="__main__":
    unittest.main()
