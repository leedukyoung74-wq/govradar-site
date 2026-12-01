import copy
from datetime import datetime, timezone
import unittest
from wmm_bm3_cyber_status_qa import evaluate, ORIGIN

NOW = datetime(2026,12,1,8,0,tzinfo=timezone.utc)
GOOD = {"at":"2026-12-01T07:55:00Z",
        "sources":{"rw":True,"kev":True,"cert":{"KISA":True,"JPCERT/CC":True,"CERT-FR":True,"NCSC":True},
                   "csaf":True,"c2":True,"abusech":"BLOCKED_TERMS"},
        "counts":{"rw":0,"kev":15,"cert":10,"csaf":8,"c2":0},
        "csaf_at":"2026-12-01T07:15:00Z",
        "abusech":{"state":"BLOCKED_TERMS","key_ok":False,"http":None,"probe":"NO_PUBLIC_PROBE"}}

class StatusContract(unittest.TestCase):
    def test_expected_terms_block_is_healthy(self):
        self.assertEqual(evaluate(GOOD,"*",NOW)["health"],"PASS")
    def test_stale_and_partial_not_healthy(self):
        v=copy.deepcopy(GOOD)
        v["at"]="2026-12-01T07:00:00Z"
        v["sources"]["cert"]["KISA"]=False
        v["csaf_at"]="2026-12-01T05:00:00Z"
        r=evaluate(v,ORIGIN,NOW)
        self.assertEqual(r["health"],"DEGRADED")
        self.assertIn("STATUS_CACHE_STALE",r["issues"])
        self.assertIn("CERT_KISA_FAILED",r["issues"])
        self.assertIn("CSAF_CACHE_STALE",r["issues"])
    def test_legacy_probe_contract_warns(self):
        v=copy.deepcopy(GOOD)
        del v["abusech"]["probe"]
        self.assertIn("NO_PUBLIC_PROBE_NOT_CONFIRMED",evaluate(v,"*",NOW)["issues"])
    def test_cors_rejected(self):
        with self.assertRaises(ValueError): evaluate(GOOD,None,NOW)
    def test_unexpected_fields_rejected(self):
        v=copy.deepcopy(GOOD)
        v["unexpected"]="synthetic"
        with self.assertRaises(ValueError): evaluate(v,"*",NOW)
    def test_no_false_zero_or_false_key_success(self):
        v=copy.deepcopy(GOOD)
        v["counts"]["csaf"]=0
        self.assertIn("CSAF_EMPTY_UNVERIFIED",evaluate(v,"*",NOW)["issues"])
        v["abusech"]["key_ok"]=True
        with self.assertRaises(ValueError): evaluate(v,"*",NOW)
    def test_missing_configuration_not_healthy(self):
        v=copy.deepcopy(GOOD)
        v["sources"]["abusech"]=v["abusech"]["state"]="CONFIG_REQUIRED"
        self.assertIn("ABUSECH_CONFIG_REQUIRED",evaluate(v,"*",NOW)["issues"])
if __name__=="__main__":
    unittest.main()
