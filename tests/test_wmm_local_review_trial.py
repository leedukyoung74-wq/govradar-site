import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_local_review_trial import run, MODEL, REVIEWER
from wmm_local_repair_trial import trial
REVIEW=REVIEWER
GOOD="def add(a,b): return a+b"
def listed(_):
    return {"models":[{"id":MODEL,"model_digest":"a"*64},{"id":REVIEW,"model_digest":"b"*64}]}
def sample(source=GOOD):
    return trial(reader=listed,generator=lambda:{"model":MODEL,"done":True,"response":json.dumps({"candidate":source})})
def reply(model,candidate,verdict="PASS"):
    return {"model":model,"done":True,"response":json.dumps({"verdict":verdict,"reason":"fixture check"})}
class ReviewTests(unittest.TestCase):
    def test_chain(self):
        r=run(REVIEW,reader=listed,trial_runner=sample,reviewer_call=reply)
        self.assertEqual(r["status"],"FIXTURE_REVIEW_ADVISORY_PASS")
        self.assertEqual(r["oracle"]["oracle"]["cases_passed"],7)
        for k in ("independent_review_verified","evidence_authenticated","apply_authorized","native_queue_attached"):
            self.assertFalse(r[k])
    def test_missing(self):
        self.assertEqual(run(REVIEW,reader=lambda _:{"models":[]},trial_runner=lambda:self.fail("called"))["status"],"HOLD_REQUIRED_MODELS_NOT_LISTED")
    def test_same_digest(self):
        def same(_):
            return {"models":[{"id":MODEL,"model_digest":"a"*64},{"id":REVIEW,"model_digest":"a"*64}]}
        self.assertEqual(run(REVIEW,reader=same,trial_runner=lambda:self.fail("called"))["status"],"HOLD_SAME_MODEL_DIGEST")
    def test_unapproved(self):
        for tag in (MODEL,"llama3.2:3b","qwen2.5:3b"):
            with self.assertRaises(ValueError): run(tag,reader=lambda _:self.fail("called"))
    def test_bad_candidate(self):
        r=run(REVIEW,reader=listed,trial_runner=lambda:sample("def add(a,b): return 5"),
              reviewer_call=lambda *_:self.fail("called"))
        self.assertEqual(r["status"],"HOLD_FIXTURE_VALIDATION")
    def test_review_rejected(self):
        self.assertEqual(run(REVIEW,reader=listed,trial_runner=sample,
                             reviewer_call=lambda m,c:reply(m,c,"FAIL"))["status"],"HOLD_REVIEW_REJECTED")
    def test_wrong_review_model(self):
        with self.assertRaises(ValueError):
            run(REVIEW,reader=listed,trial_runner=sample,reviewer_call=lambda m,c:reply(MODEL,c))
    def test_malformed_review(self):
        for raw in ('{"verdict":"PASS","verdict":"FAIL","reason":"x"}','{"verdict":"PASS","reason":"x","command":"run"}'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                run(REVIEW,reader=listed,trial_runner=sample,
                    reviewer_call=lambda m,c:{**reply(m,c),"response":raw})
    def test_changed_after_review(self):
        items=iter([listed(None),listed(None),{"models":[{"id":MODEL,"model_digest":"a"*64}]}])
        self.assertEqual(run(REVIEW,reader=lambda _:next(items),trial_runner=sample,reviewer_call=reply)["status"],"HOLD_INVENTORY_CHANGED")
