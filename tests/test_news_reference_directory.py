import pathlib,sys,unittest,json
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from news_reference_directory import make
class NewsReferenceTests(unittest.TestCase):
    def test_complete_scope_and_separate_categories(self):
        x=make(ROOT);r=x["countries"]
        self.assertEqual(len(r),216)
        self.assertEqual(sum(v["kind"]=="country" for v in r.values()),193)
        self.assertEqual(sum(v["kind"]=="region" for v in r.values()),23)
        self.assertEqual(sum(len(v["publishers"]) for v in r.values() if v["kind"]=="country"),560)
        self.assertEqual(len(r["DK-GL"]["publishers"]),2)
        self.assertEqual(r["KP"]["publishers"],[])
        self.assertTrue(r["KP"]["supplemental"])
        self.assertEqual(x["status"],"REFERENCE_LINKS_NOT_FACT_CHECKED")
    def test_runtime_assets_have_explicit_reference_and_region_contract(self):
        s=(ROOT/"web/site.js").read_text()
        n=(ROOT/"cf/extra/assets/newsbox.js").read_text()
        p=(ROOT/"tools/site_polish.py").read_text()
        self.assertIn('news-reference-directory.json',n)
        self.assertIn('REFERENCE_LINKS_NOT_FACT_CHECKED',n)
        self.assertIn('httpsURL(x.u)',n)
        self.assertIn('allowed.indexOf(match[1])',s)
        self.assertIn('([A-Z]{2}(?:-[A-Z0-9]{2,6})?)',p)
        for r in json.loads((ROOT/"src/regions.json").read_text()):
            self.assertIn('"'+r["iso"]+'"',s)
if __name__=="__main__":unittest.main()
