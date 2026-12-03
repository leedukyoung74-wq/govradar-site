"""Synthetic fixtures only, no actual benchmark claims."""
import copy
import datetime as dt
import hashlib
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_model_benchmark import aggregate_benchmark, advisory_rank
from wmm_model_policy import WEIGHTS

NOW=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
ROLE="patch_author"
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def bundle():
    model={"id":"fixture:a","family":"fixture","model_digest":sha("model"),
           "verified_at":NOW.isoformat(),"verified":True,"available":True,
           "license_ok":True,"security_ok":True,"cost_microusd":0}
    samples=[]
    for i in range(5):
        samples.append({"model_id":model["id"],"model_digest":model["model_digest"],
            "role":ROLE,"task_id":f"task{i}","run_id":f"run{i}",
            "result_sha256":sha(f"result{i}"),"test_log_sha256":sha(f"test{i}"),
            "review_log_sha256":sha(f"review{i}"),"reviewer_id":"other:b",
            "reviewer_family":"other","actual_call":True,"review_completed":True,
            "cost_microusd":0,"completed_at":NOW.isoformat(),"metrics":dict.fromkeys(WEIGHTS,100)})
    return {"model":model,"samples":samples}
def aggregate(b): return aggregate_benchmark(b["model"],ROLE,b["samples"],NOW)

class BenchmarkTests(unittest.TestCase):
    def test_aggregate(self):
        r=aggregate(bundle())
        self.assertEqual(r["samples"],5)
        self.assertFalse(r["execution_requested"])
        self.assertEqual(r["evidence_status"],"STRUCTURE_ONLY_EXTERNAL_AUTHENTICATION_REQUIRED")
    def test_rank(self):
        self.assertEqual(advisory_rank([bundle()],ROLE,NOW)["ranked"][0]["score_basis_points"],10000)
    def test_min_samples(self):
        b=bundle();b["samples"].pop()
        with self.assertRaises(ValueError): aggregate(b)
    def test_duplicate(self):
        for key in ("task_id","run_id","result_sha256"):
            b=bundle();b["samples"][1][key]=b["samples"][0][key]
            with self.subTest(key=key),self.assertRaises(ValueError): aggregate(b)
    def test_independence(self):
        b=bundle();b["samples"][0]["reviewer_family"]="fixture"
        with self.assertRaises(ValueError): aggregate(b)
    def test_digest_mismatch(self):
        b=bundle();b["samples"][0]["model_digest"]=sha("other")
        with self.assertRaises(ValueError): aggregate(b)
    def test_stale_future(self):
        for delta in (-73,1):
            b=bundle();b["samples"][0]["completed_at"]=(NOW+dt.timedelta(hours=delta)).isoformat()
            with self.assertRaises(ValueError): aggregate(b)
    def test_cost(self):
        for value in (False,None,1,"0"):
            b=bundle();b["samples"][0]["cost_microusd"]=value
            with self.assertRaises(ValueError): aggregate(b)
    def test_missing_actual_call(self):
        b=bundle();b["samples"][0]["actual_call"]="true"
        with self.assertRaises(ValueError): aggregate(b)
    def test_missing_log(self):
        b=bundle();del b["samples"][0]["review_log_sha256"]
        with self.assertRaises(ValueError): aggregate(b)
    def test_failed_sample_counts(self):
        b=bundle();b["samples"][0]["metrics"]["success"]=0
        self.assertEqual(aggregate(b)["metrics"]["success"],80)
    def test_discovery_not_verified(self):
        b=bundle();b["model"]["verified"]=False
        with self.assertRaises(ValueError): aggregate(b)
    def test_oldest_evidence(self):
        b=bundle();old=NOW-dt.timedelta(hours=70)
        b["samples"][0]["completed_at"]=old.isoformat()
        self.assertEqual(aggregate(b)["verified_at"],old.isoformat())
