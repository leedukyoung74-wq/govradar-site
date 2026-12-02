import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from wmm_industry_wdi import INDICATORS,collect,parse,geography,endpoint

def sample(code,value=0,year="2024",iso="KOR"):
    return [{"pages":1},[{"indicator":{"id":code},"countryiso3code":iso,"date":year,"value":value}]]

class IndustryWDITests(unittest.TestCase):
    def test_exact_region_no_parent_substitution(self):
        m=geography(ROOT)
        self.assertEqual(m["KOR"],"KR")
        self.assertEqual(m["HKG"],"CN-HK")
        self.assertEqual(m["CHN"],"CN")
        self.assertNotIn("TW",m.values())
    def test_zero_valid_and_aggregate_ignored(self):
        code=next(iter(INDICATORS))
        x=sample(code)
        x[1]+=sample(code,1,iso="WLD")[1]
        self.assertEqual(parse(x,code,{"KOR":"KR"},2026),{"KR":{"value":0,"year":2024}})
    def test_wrong_code_duplicate_and_pagination_rejected(self):
        code=next(iter(INDICATORS))
        for x in (sample("wrong"),[{"pages":2},sample(code)[1]],[{"pages":1},sample(code)[1]*2],sample(code,1,"2099")):
            with self.assertRaises(ValueError):
                parse(x,code,{"KOR":"KR"},2026)
    def test_failure_keeps_previous_without_fake_success(self):
        code=next(iter(INDICATORS))
        first=collect({"KOR":"KR"},fetch=lambda _:sample(code),pause=lambda _:None,limit=1)
        def fail(_): raise OSError("offline")
        second=collect({"KOR":"KR"},old=first,fetch=fail,pause=lambda _:None,limit=1)
        self.assertEqual(second["successful_indicators"],0)
        self.assertEqual(second["indicators"][code]["status"],"DELAYED")
        self.assertEqual(first["indicators"][code]["observations"],second["indicators"][code]["observations"])
        self.assertEqual(first["indicators"][code]["last_success"],second["indicators"][code]["last_success"])
    def test_request_allowlist(self):
        with self.assertRaises(ValueError): endpoint("https://invalid.example")
