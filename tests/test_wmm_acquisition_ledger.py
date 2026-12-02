import datetime as dt,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_acquisition_ledger import ledger
from wmm_industry_routes import make,read

class AcquisitionLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=make(ROOT)
        cls.r=read(ROOT,"src/wmm_acquisition_dimensions.json")
        cls.day=dt.date(2026,12,2)
    def test_no_links_count_as_facts(self):
        out=ledger(self.c,self.r,day=self.day)
        c=out["coverage"]
        self.assertEqual(c["routes"],8640)
        self.assertEqual(c["fields"],216000)
        self.assertEqual(c["missing_fields"],216000)
        self.assertEqual(c["unregistered_region_fields"],0)
        self.assertEqual(c["target_fields"],216000)
        self.assertEqual(c["target_routes"],8640)
        self.assertEqual(c["verified_fields"],0)
        self.assertEqual(len({x["route"] for x in out["discovery_queue"]}),8640)
    def test_actual_candidates_do_not_create_verified_fields(self):
        data={"count":3,"updated":"2026-12-02T05:42Z","items":[
            {"iso":"KR","sid":"a","url":"https://example.org/a","title":"solar power"},
            {"iso":"KR","sid":"b","url":"https://example.org/b","title":"unclassified"},
            {"iso":"XX","sid":"c","url":"https://example.org/c","title":"solar power"}]}
        out=ledger(self.c,self.r,data,day=self.day)
        self.assertEqual(out["routes"]["KR/07"]["field_overrides"],{"public_tender":"CANDIDATE_UNVERIFIED"})
        self.assertEqual(out["coverage"]["verified_fields"],0)
        self.assertEqual(out["snapshot"]["unclassified_tender_ids"],["b"])
        self.assertEqual(out["snapshot"]["unsupported_geography_tender_ids"],["c"])
    def test_broad_statistics_not_exact_market_size_or_region(self):
        stats={"indicators":{"X":{"status":"SOURCE_RESPONSE_OK","relationship":"CONTEXT_INDICATOR_NOT_EXACT_INDUSTRY_SIZE",
            "related_industries":["07"],"observations":{"CN":{"year":2024,"value":5}}}}}
        out=ledger(self.c,self.r,statistics=stats,day=self.day)
        self.assertEqual(out["routes"]["CN/07"]["context_observations"][0]["year"],2024)
        self.assertEqual(out["routes"]["CN/07"]["field_overrides"],{})
        self.assertEqual(out["routes"]["CN-HK/07"]["context_observations"],[])
    def test_bad_snapshot_fails_closed(self):
        with self.assertRaises(ValueError): ledger(self.c,self.r,{"count":1,"items":[]},day=self.day)
    def test_daily_rotation_and_priority(self):
        a=ledger(self.c,self.r,day=self.day)["discovery_queue"]
        b=ledger(self.c,self.r,day=self.day+dt.timedelta(days=1))["discovery_queue"]
        self.assertNotEqual(a[0]["route"],b[0]["route"])
        self.assertEqual([r["priority"] for r in a],sorted(r["priority"] for r in a))
