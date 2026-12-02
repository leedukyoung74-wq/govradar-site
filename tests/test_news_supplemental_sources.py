import pathlib,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from news_supplemental_sources import load
from country_news_sources import load_directory
class SupplementTest(unittest.TestCase):
    def test_separate_source_counts(self):
        d=load(ROOT); country,_=load_directory(ROOT)
        for iso in ("KP","ER","KI","NR","TV"):
            self.assertEqual(country[iso],[])
            self.assertTrue(d[iso])
        self.assertTrue(d["DK-GL"])
        self.assertEqual(len(country["KM"]),3)
    def test_search_safety_contract(self):
        s=(ROOT/"cf/functions/api/news.js").read_text()
        for word in ("REGION_NAMES","SEARCH_HEADLINES_NOT_FACT_CHECKED","u.protocol === \"https:\"","x.d <= Date.now()"):
            self.assertIn(word,s)
if __name__=="__main__":unittest.main()
