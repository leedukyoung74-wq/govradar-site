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
        self.assertEqual(c["coverage"]["target_routes"],8640)
        self.assertEqual(c["coverage"]["regions"],23)
        self.assertEqual(c["coverage"]["target_fields"],216000)
        self.assertNotIn("region_pending",c["coverage"])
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
    def test_all_seven_locales_render_40_translated_sector_labels(self):
        from html import escape
        self.assertEqual(self.catalog["sector_labels_status"],
                         "DRAFT_TRANSLATION_PENDING_INDEPENDENT_REVIEW")
        iso="KR"
        self.assertIn(iso,self.catalog["countries"])
        for lang in ("ko","en","es","fr","ar","vi","id"):
            with self.subTest(lang=lang):
                html=render(self.catalog,iso,lang)
                self.assertIn('lang="'+lang+'"',html)
                self.assertEqual(html.count("<li>"),40)
                self.assertEqual(html.count('rel="noopener noreferrer nofollow"'),40)
                self.assertIn('dir="rtl"',html) if lang=="ar" else self.assertNotIn('dir="rtl"',html)
                self.assertNotIn("LIVE_VERIFIED",html)
                for sector in self.catalog["sectors"]:
                    if lang=="ko": label=sector["ko"]
                    elif lang=="en": label=sector["en"]
                    else: label=self.catalog["sector_labels"][sector["id"]][lang]
                    self.assertIn(escape(label),html)
    def test_localized_disclaimer_never_claims_live_collection(self):
        summary={
            "ko":"실제 자동 수집이나 사실 검증 완료를 의미하지 않습니다",
            "en":"Not a live data feed or verified",
            "es":"No son datos recopilados en tiempo real",
            "fr":"ni une collecte en direct",
            "ar":"لا تعني جمع بيانات مباشرًا",
            "vi":"Đây không phải nguồn dữ liệu thu thập trực tiếp",
            "id":"Ini bukan pengumpulan data langsung",
        }
        for lang,word in summary.items():
            with self.subTest(lang=lang):
                self.assertIn(word,render(self.catalog,"KR",lang))
    def test_render_has_40_links(self):
        for iso in self.catalog["countries"]:
            self.assertEqual(render(self.catalog,iso,"ko").count('<li>'),40)
