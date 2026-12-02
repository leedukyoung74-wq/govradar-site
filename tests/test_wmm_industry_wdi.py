import sys,unittest
from urllib.error import HTTPError, URLError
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
    def test_transient_503_once_then_recovered_with_provenance(self):
        code=next(iter(INDICATORS))
        calls=[]
        waits=[]
        def fetch(_):
            calls.append(True)
            if len(calls)==1:
                raise HTTPError(endpoint(code),503,"temporary",None,None)
            return sample(code,value=7.5)
        out=collect({"KOR":"KR"},fetch=fetch,pause=waits.append,limit=1)
        row=out["indicators"][code]
        self.assertEqual(out["successful_indicators"],1)
        self.assertEqual(row["status"],"SOURCE_RESPONSE_OK")
        self.assertEqual(row["attempts"],2)
        self.assertEqual(row["observations"]["KR"]["value"],7.5)
        self.assertEqual(waits,[2])
        self.assertEqual(len(calls),2)
    def test_persistent_503_stays_failed_not_fake_success(self):
        code=next(iter(INDICATORS))
        calls=[]
        def fetch(_):
            calls.append(1)
            raise HTTPError(endpoint(code),503,"unavailable",None,None)
        out=collect({"KOR":"KR"},fetch=fetch,pause=lambda _:None,limit=1)
        row=out["indicators"][code]
        self.assertEqual(out["successful_indicators"],0)
        self.assertEqual(row["status"],"FAILED")
        self.assertEqual(row["attempts"],2)
        self.assertEqual(row["error"],"HTTPError")
        self.assertEqual(row["http_status"],503)
        self.assertEqual(len(calls),2)
    def test_non_retriable_404_or_bad_schema_not_replayed(self):
        code=next(iter(INDICATORS))
        for cause in ("404","schema"):
            calls=[]
            def fetch(_):
                calls.append(1)
                if cause=="404":
                    raise HTTPError(endpoint(code),404,"unknown",None,None)
                return {"error":"invalid source response"}
            out=collect({"KOR":"KR"},fetch=fetch,pause=lambda _:None,limit=1)
            row=out["indicators"][code]
            self.assertEqual(row["status"],"FAILED")
            self.assertEqual(row["attempts"],1)
            self.assertEqual(len(calls),1)
    def test_timeout_retry_does_not_advance_old_success_on_failure(self):
        code=next(iter(INDICATORS))
        original=collect({"KOR":"KR"},fetch=lambda _:sample(code,value=1),
                         pause=lambda _:None,limit=1)
        tries=[]
        def timed_out(_):
            tries.append(1)
            raise TimeoutError("fixture")
        updated=collect({"KOR":"KR"},old=original,fetch=timed_out,
                        pause=lambda _:None,limit=1)
        row=updated["indicators"][code]
        self.assertEqual(updated["successful_indicators"],0)
        self.assertEqual(row["status"],"DELAYED")
        self.assertEqual(row["observations"],original["indicators"][code]["observations"])
        self.assertEqual(row["last_success"],original["indicators"][code]["last_success"])
        self.assertEqual(len(tries),2)
    def test_request_allowlist(self):
        with self.assertRaises(ValueError): endpoint("https://invalid.example")
