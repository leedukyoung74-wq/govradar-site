"""Synthetic policy tests; no actual AI model availability is claimed."""
import copy
import json
import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_model_policy import rank_candidates, next_candidate, WEIGHTS

NOW=dt.datetime(2026,12,3,1,tzinfo=dt.timezone.utc)
def model(mid="test:a",score=90):
    return {"id":mid,"family":mid,"roles":["patch_author","independent_reviewer"],
            "verified":True,"available":True,"license_ok":True,"security_ok":True,
            "cost_microusd":0,"samples":5,"verified_at":NOW.isoformat(),
            "metrics":dict.fromkeys(WEIGHTS,score)}

class ModelPolicyTests(unittest.TestCase):
    def rank(self,rows,**kw):
        return rank_candidates(rows,"patch_author",NOW,**kw)
    def test_weight_sum(self):
        self.assertEqual(sum(WEIGHTS.values()),100)
    def test_rank_deterministic(self):
        self.assertEqual([x["id"] for x in self.rank([model("b",90),model("a",90),model("c",99)])["ranked"]],["c","a","b"])
    def test_cost_gate(self):
        for value in (None,False,1,-1,"0"):
            x=model();x["cost_microusd"]=value
            self.assertFalse(self.rank([x])["ranked"])
    def test_unverified_gate(self):
        x=model();x["verified"]="true"
        self.assertFalse(self.rank([x])["ranked"])
    def test_license_security_availability(self):
        for key in ("license_ok","security_ok","available"):
            x=model();x[key]=False
            self.assertFalse(self.rank([x])["ranked"])
    def test_stale_future(self):
        for delta in (-73,1):
            x=model();x["verified_at"]=(NOW+dt.timedelta(hours=delta)).isoformat()
            self.assertFalse(self.rank([x])["ranked"])
    def test_samples(self):
        x=model();x["samples"]=4
        self.assertFalse(self.rank([x])["ranked"])
    def test_bad_metric(self):
        x=model();x["metrics"]["accuracy"]=True
        self.assertFalse(self.rank([x])["ranked"])
    def test_threshold(self):
        self.assertFalse(self.rank([model(score=79)])["ranked"])
        self.assertTrue(self.rank([model(score=80)])["ranked"])
    def test_role(self):
        x=model();x["roles"]=["frontend"]
        self.assertFalse(self.rank([x])["ranked"])
    def test_duplicates(self):
        with self.assertRaises(ValueError):
            self.rank([model(),model()])
    def test_max_fifty(self):
        result=self.rank([model(str(i)) for i in range(51)])
        self.assertEqual(len(result["ranked"]),50)
        self.assertEqual(result["eligible_count"],51)
    def test_fallback(self):
        r=next_candidate([model("a",99),model("b",90)],"patch_author",NOW,attempted=["a"])
        self.assertEqual(r["candidate"]["id"],"b")
        self.assertFalse(r["execution_requested"])
    def test_retry_limit(self):
        r=next_candidate([model()],"patch_author",NOW,attempted=["a","b","c"])
        self.assertEqual(r["status"],"HOLD_RETRY_LIMIT")
    def test_independent_family(self):
        x=model("b");x["family"]="shared"
        r=rank_candidates([x],"independent_reviewer",NOW,exclude_families=["shared"])
        self.assertFalse(r["ranked"])
    def test_empty(self):
        self.assertEqual(next_candidate([],"patch_author",NOW)["status"],"HOLD_NO_ELIGIBLE_MODEL")

    def test_known_research_license_hold(self):
        for mid in ("qwen2.5:3b","QWEN2.5-CODER:3B","Qwen/Qwen2.5-Coder-3B-Instruct"):
            result=self.rank([model(mid)])
            self.assertFalse(result["ranked"])
            self.assertEqual(result["rejected"][0]["reason"],"KNOWN_RESEARCH_LICENSE_HOLD")
    def test_observed_license_ledger_no_promotion(self):
        path=Path(__file__).resolve().parents[1]/"docs/wmm_ai_license_observations_20261203.json"
        rows=json.loads(path.read_text(encoding="utf-8"))["records"]
        self.assertEqual(len(rows),8)
        self.assertEqual(sum(x["status"]=="HOLD_NONCOMMERCIAL" for x in rows),2)
        self.assertEqual(sum(x["status"]=="PERMISSIVE_METADATA_ONLY" for x in rows),5)
        self.assertTrue(all(x["license_ok"] is False and x["verified"] is False and x["execution_requested"] is False for x in rows))
