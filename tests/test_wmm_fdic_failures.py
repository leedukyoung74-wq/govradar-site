import datetime as dt
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_fdic_failures import parse, collect
NOW=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
HEAD="Bank Name,City,State,Cert,Acquiring Institution,Closing Date,Fund\n"
ROW="Fixture Bank,Example,IL,12345,Fixture Acquirer,01-May-26,123\n"
class FdicTests(unittest.TestCase):
    def test_fixture_not_live(self):
        r=collect(NOW,reader=lambda:(HEAD+ROW).encode())
        self.assertEqual(r["events"][0]["event_date"],"2026-05-01")
        self.assertFalse(r["real_time_verified"])
        self.assertFalse(r["events"][0]["risk_prediction"])
    def test_bad_input(self):
        for data in ("",HEAD,"<html>error</html>",HEAD+ROW.replace("01-May-26","01-May-27"),
                     HEAD+ROW.replace("12345","unknown"),HEAD+ROW.replace(",IL,",",unknown,")):
            with self.subTest(data=data),self.assertRaises(ValueError):
                parse(data.encode(),NOW)
    def test_duplicate_conflict(self):
        self.assertEqual(len(parse((HEAD+ROW+ROW).encode(),NOW)),1)
        with self.assertRaises(ValueError): parse((HEAD+ROW+ROW.replace("Fixture Bank","Other Bank")).encode(),NOW)
    def test_seed_no_live_claim(self):
        seed=json.loads((Path(__file__).resolve().parents[1]/"docs/wmm_financial_radar_seed_20261203.json").read_text(encoding="utf-8"))
        self.assertEqual(len(seed["cbdc"]),6)
        self.assertTrue(all(not x["live_verified"] and not x["current_stage_verified"] for x in seed["cbdc"]))
        self.assertFalse(seed["policy"]["scheduled"])
        self.assertTrue(seed["policy"]["no_automatic_causal_link_between_cbdc_and_insolvency"])
