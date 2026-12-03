import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_local_repair_trial import trial, MODEL, BASELINE
def listed(_):
    return {"models":[{"id":MODEL,"model_digest":"a"*64}]}
def reply(candidate="def add(a, b):\n    return a + b\n"):
    return {"model":MODEL,"done":True,"response":json.dumps({"candidate":candidate})}
class TrialTests(unittest.TestCase):
    def test_candidate_only(self):
        r=trial(reader=listed,generator=reply)
        self.assertEqual(r["status"],"STATIC_CANDIDATE_INSPECTED")
        for key in ("tests_executed","apply_authorized","independent_review_verified",
                    "evidence_authenticated","native_queue_attached","benchmark_verified"):
            self.assertFalse(r[key])
        self.assertTrue(r["fixture_only"])
    def test_missing_model(self):
        r=trial(reader=lambda _:{"models":[]},generator=lambda:self.fail("unexpected call"))
        self.assertEqual(r["status"],"HOLD_MODEL_NOT_LISTED")
    def test_model_changed(self):
        items=iter([listed(None),{"models":[{"id":MODEL,"model_digest":"b"*64}]}])
        self.assertEqual(trial(reader=lambda _:next(items),generator=reply)["status"],"HOLD_MODEL_CHANGED")
    def test_same_source(self):
        with self.assertRaises(ValueError): trial(reader=listed,generator=lambda:reply(BASELINE))
    def test_syntax(self):
        with self.assertRaises(SyntaxError): trial(reader=listed,generator=lambda:reply("def broken("))
    def test_bad_json(self):
        for raw in ("not json",'{"candidate":"a","candidate":"b"}','{"candidate":"x","command":"run"}'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                trial(reader=listed,generator=lambda:{**reply(),"response":raw})
    def test_bad_response(self):
        with self.assertRaises(ValueError): trial(reader=listed,generator=lambda:{**reply(),"done":False})
    def test_deleted_symbol(self):
        self.assertEqual(trial(reader=listed,generator=lambda:reply("def other():\n    return 1\n"))["status"],"HOLD_SYMBOL_REMOVAL")
    def test_network_error(self):
        def fail(): raise OSError("offline")
        with self.assertRaises(OSError): trial(reader=listed,generator=fail)
