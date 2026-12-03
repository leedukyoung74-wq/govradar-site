import sys
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_diagnostic_receipt import inspect_report, read_report
NOW=datetime(2026,12,3,tzinfo=timezone.utc)
def report():
    return {"schema":"WMM_LOCAL_DIAGNOSTIC_V1","run_id":"a"*32,
        "observed_at":NOW.isoformat(),"completed_at":NOW.isoformat(),
        "mode":"READ_ONLY_INVENTORY","status":"INVENTORY_ONLY",
        "steps":[{"name":"inventory","status":"PASS","missing":[]}],
        "native_queue_attached":False,"production_deployed":False,
        "apply_authorized":False,"evidence_authenticated":False,
        "commercial_approved":False,"evaluation_models":{"coder":"qwen2.5-coder:1.5b","reviewer":"granite3.3:2b"},
        "package_identity":{"source_commit":"b"*40,"manifest_sha256":"c"*64,
            "package_consistency_checked":True,"publisher_authenticated":False,"package_files_checked":10}}
def check(r,seen=()):
    return inspect_report(r,expected_commit="b"*40,expected_manifest_sha256="c"*64,now=NOW,seen_run_ids=seen)
class ReceiptTests(unittest.TestCase):
    def test_inventory_only(self):
        r=check(report())
        self.assertEqual(r["status"],"INVENTORY_RECEIPT_ONLY")
        self.assertFalse(r["execution_requested"])
    def test_replay(self):
        self.assertEqual(check(report(),["a"*32])["status"],"HOLD_REPLAY")
    def test_wrong_package(self):
        r=report();r["package_identity"]["manifest_sha256"]="d"*64
        self.assertEqual(check(r)["status"],"HOLD_PACKAGE_IDENTITY")
    def test_stale(self):
        r=report();r["completed_at"]=r["observed_at"]=(NOW-timedelta(hours=73)).isoformat()
        self.assertEqual(check(r)["status"],"HOLD_TIME_WINDOW")
    def test_authority_claim(self):
        r=report();r["apply_authorized"]=True
        self.assertEqual(check(r)["status"],"HOLD_UNSUPPORTED_AUTHORITY_CLAIM")
    def test_fabricated_pass(self):
        r=report();r["mode"]="OPT_IN_LOCAL_TRIAL";r["status"]="FIXTURE_CHAIN_ADVISORY_PASS"
        self.assertEqual(check(r)["status"],"HOLD_STEP_EVIDENCE")
    def test_hold_receipt(self):
        r=report();r["status"]="HOLD_DIAGNOSTIC_ERROR"
        self.assertEqual(check(r)["status"],"DIAGNOSTIC_HOLD_RECORDED")
    def test_advisory_chain(self):
        from wmm_local_review_trial import run,MODEL
        from wmm_local_diagnostic import REVIEWER
        from wmm_local_repair_trial import trial
        from wmm_candidate_inspection import digest
        import json
        def listed(_): return {"models":[{"id":MODEL,"model_digest":"a"*64},{"id":REVIEWER,"model_digest":"b"*64}]}
        def coder(): return {"model":MODEL,"done":True,"response":json.dumps({"candidate":"def add(a,b): return a+b"})}
        def reviewer(m,c): return {"model":m,"done":True,"response":json.dumps({"verdict":"PASS","reason":"fixture"})}
        v=run(REVIEWER,reader=listed,trial_runner=lambda:trial(reader=listed,generator=coder),reviewer_call=reviewer)
        r=report();r["mode"]="OPT_IN_LOCAL_TRIAL";r["status"]="FIXTURE_CHAIN_ADVISORY_PASS"
        r["steps"] += [{"name":"coder_smoke","status":"LOCAL_SMOKE_PASS","evidence":{"status":"LOCAL_SMOKE_PASS","model":MODEL,
            "actual_call":True,"response_sha256":digest("WMM_LOCAL_READY"),"model_digest":"a"*64,"benchmark_verified":False}},
            {"name":"fixture_review","status":"FIXTURE_REVIEW_ADVISORY_PASS","evidence":v}]
        out=check(r)
        self.assertEqual(out["status"],"ADVISORY_RECEIPT_ONLY_AUTHENTICATION_REQUIRED")
        self.assertFalse(out["evidence_authenticated"])
        original_hash=v["candidate_sha256"]
        v["candidate_sha256"]="f"*64
        self.assertEqual(check(r)["status"],"HOLD_STEP_EVIDENCE")
        v["candidate_sha256"]=original_hash
        v["review"]["reason"]="tampered"
        self.assertEqual(check(r)["status"],"HOLD_STEP_EVIDENCE")
        v["review"]["reason"]="fixture"
        cases=v["oracle"]["oracle"]["cases"]
        cases[0]["actual"]=999
        self.assertEqual(check(r)["status"],"HOLD_STEP_EVIDENCE")
        cases[0]["actual"]=0
        r["steps"][0]["missing"]=["missing-model"]
        self.assertEqual(check(r)["status"],"HOLD_STEP_EVIDENCE")

    def test_bounded_read(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"report.json"
            p.write_text('{"a":1,"a":2}')
            with self.assertRaises(ValueError): read_report(p)
            p.write_bytes(b"x"*256001)
            with self.assertRaises(ValueError): read_report(p)
            p.write_text('{"a":1}')
            self.assertEqual(read_report(p),{"a":1})
    def test_invalid_replay_inventory(self):
        with self.assertRaises(ValueError): check(report(),"a"*32)


    def test_legacy_profile_hold(self):
        r=report()
        r["evaluation_models"]={"coder":"qwen2.5-coder:3b","reviewer":"llama3.2:3b"}
        self.assertEqual(check(r)["status"],"HOLD_EVALUATION_PROFILE")
        r=report();r["commercial_approved"]=True
        self.assertEqual(check(r)["status"],"HOLD_EVALUATION_PROFILE")
