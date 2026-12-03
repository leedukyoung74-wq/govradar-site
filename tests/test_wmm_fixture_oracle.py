import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_fixture_oracle import evaluate_add_fixture,evaluate_trial,run
from wmm_local_repair_trial import trial,MODEL,BASELINE
GOOD="def add(a, b):\n    return a + b\n"
def sample(source=GOOD):
    return trial(reader=lambda _:{"models":[{"id":MODEL,"model_digest":"a"*64}]},
                 generator=lambda:{"model":MODEL,"done":True,"response":json.dumps({"candidate":source})})
class OracleTests(unittest.TestCase):
    def test_expected(self):
        r=evaluate_add_fixture(GOOD)
        self.assertEqual(r["cases_passed"],7)
        self.assertFalse(r["generated_code_executed"])
    def test_reverse(self):
        self.assertEqual(evaluate_add_fixture("def add(a,b): return b+a")["status"],"FIXTURE_ORACLE_PASS")
    def test_wrong_behavior(self):
        for source in (BASELINE,"def add(a,b): return 5","def add(a,b): return a+b+1"):
            self.assertEqual(evaluate_add_fixture(source)["cases_passed"],0)
    def test_extra_code_rejected(self):
        for source in ("import os\n"+GOOD,GOOD+"\nprint(1)","@print\n"+GOOD,
                       "def add(a,b=1): return a+b","def add(a,b):\n    return a.__add__(b)"):
            self.assertEqual(evaluate_add_fixture(source)["status"],"HOLD_UNSUPPORTED_FIXTURE_AST")
    def test_bad_source(self):
        with self.assertRaises(ValueError): evaluate_add_fixture("x"*4097)
        with self.assertRaises(SyntaxError): evaluate_add_fixture("def broken(")
    def test_trial_chain(self):
        r=run(trial_runner=sample)
        self.assertEqual(r["status"],"FIXTURE_ORACLE_PASS")
        for key in ("apply_authorized","independent_review_verified","evidence_authenticated","native_queue_attached"):
            self.assertFalse(r[key])
    def test_tampering(self):
        r=sample();r["candidate"]="def add(a,b): return b+a"
        with self.assertRaises(ValueError): evaluate_trial(r)
    def test_wrong_baseline(self):
        r=sample();r["baseline"]="changed"
        with self.assertRaises(ValueError): evaluate_trial(r)
    def test_hold_propagates(self):
        r=sample();r["status"]="HOLD_MODEL_CHANGED"
        self.assertEqual(evaluate_trial(r)["status"],"HOLD_TRIAL_NOT_INSPECTED")

    def test_inspection_evidence_recomputed(self):
        for field,value in (("changed_lines",1),("diff_sha256","f"*64),("apply_authorized",True),("compiled_without_execution",False)):
            r=sample();r["inspection"][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError): evaluate_trial(r)
