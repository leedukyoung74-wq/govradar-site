import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_sec_distress_review import extract
NOW=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
CIK="0000123456"
def fixture():
    return {"cik":"123456","name":"Synthetic issuer","sic":"3571","filings":{"recent":{
        "form":["8-K","8-K/A","10-K"],"filingDate":["2026-12-02","2026-12-01","2026-12-01"],
        "accessionNumber":["0000123456-26-000001","0000123456-26-000002","0000123456-26-000003"],
        "items":["1.03,2.04","2.04","1.03"]}}}
class SecDistressTests(unittest.TestCase):
    def test_topics_not_verdicts(self):
        r=extract(fixture(),CIK,NOW)
        self.assertEqual(len(r["events"]),3)
        self.assertTrue(all(not x["bankruptcy_confirmed"] and not x["default_confirmed"] and not x["risk_prediction"] for x in r["events"]))
        self.assertEqual(r["events"][0]["sic"],"3571")
    def test_future_and_invalid_issuer(self):
        with self.assertRaises(ValueError): extract(fixture(),"0000000001",NOW)
        r=fixture();r["filings"]["recent"]["filingDate"][0]="2026-12-04"
        with self.assertRaises(ValueError): extract(r,CIK,NOW)
    def test_malformed_columns(self):
        r=fixture();r["filings"]["recent"]["items"]=[]
        with self.assertRaises(ValueError): extract(r,CIK,NOW)
    def test_old_filings_not_new(self):
        self.assertEqual(len(extract(fixture(),CIK,NOW,lookback_days=1)["events"]),2)
