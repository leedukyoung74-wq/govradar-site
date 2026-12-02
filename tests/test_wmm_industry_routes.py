import sys, unittest
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_industry_routes import make, classify_tenders, render

class IndustryRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=make(ROOT)
    def test_scope_no_fake_region(self):
        c=self.catalog
        self.assertEqual(len(c["countries"]),216)
        self.assertEqual(c["coverage"]["routes"],8640)
        self.assertEqual(c["coverage"]["target_routes"],8680)
        self.assertEqual(c["coverage"]["region_pending"],1)
        self.assertEqual(c["coverage"]["live_verified_routes"],0)
    def test_every_route_is_unique_scoped_and_unverified(self):
        c=self.catalog
        for iso,row in c["countries"].items():
            self.assertEqual(len(row["industries"]),40)
            self.assertEqual(len({r["industry"] for r in row["industries"]}),40)
            for route in row["industries"]:
                self.assertFalse(route["live_verified"])
                self.assertEqual(route["status"],"DISCOVERY_ROUTE_ONLY")
                q=parse_qs(urlsplit(route["discovery_url"]).query)["q"][0]
                self.assertIn('"'+row["en"]+'"',q)
                self.assertTrue(all(0<=i<len(row["local_references"]) for i in route["local_specialist_candidates"]))
                self.assertTrue(all(ref in c["international_reference_candidates"] for ref in route["international_references"]))
    def test_tender_candidates_not_confirmed(self):
        c=self.catalog
        iso=next(iter(c["countries"]))
        result=classify_tenders({"updated":"2026-12-01","items":[{"iso":iso,"title":"solar power and railway","sid":"one"},{"iso":iso,"title":"unclassified example","sid":"two"},{"iso":"INVALID","title":"railway"}]},c)
        self.assertEqual(result["status"],"NOT_FACT_CHECKED")
        self.assertEqual(len(result["items"]),2)
        self.assertEqual(result["items"][0]["industry_candidates"],["07","12"])
        self.assertEqual(result["items"][1]["status"],"UNCLASSIFIED")
    def test_render_has_40_links(self):
        for iso in self.catalog["countries"]:
            self.assertEqual(render(self.catalog,iso,"ko").count('<li>'),40)
