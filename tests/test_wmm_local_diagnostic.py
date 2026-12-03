import sys
import tempfile
import json
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_local_diagnostic import diagnose, save_report, MODEL, REVIEWER
def listed(_): return {"models":[{"id":MODEL},{"id":REVIEWER}]}
def smoke(_): return {"status":"LOCAL_SMOKE_PASS"}
def review(_): return {"status":"FIXTURE_REVIEW_ADVISORY_PASS"}
class DiagnosticTests(unittest.TestCase):
    def test_default_no_generation(self):
        r=diagnose(reader=listed,smoke=lambda _:self.fail("call"),review=lambda _:self.fail("call"))
        self.assertEqual(r["status"],"INVENTORY_ONLY")
    def test_missing(self):
        r=diagnose(live=True,reader=lambda _:{"models":[]},smoke=lambda _:self.fail("call"))
        self.assertEqual(r["status"],"HOLD_REQUIRED_MODELS")
    def test_smoke_failure(self):
        r=diagnose(live=True,reader=listed,smoke=lambda _:{"status":"HOLD"},review=lambda _:self.fail("call"))
        self.assertEqual(r["status"],"HOLD_CODER_SMOKE")
    def test_review_failure(self):
        r=diagnose(live=True,reader=listed,smoke=smoke,review=lambda _:{"status":"HOLD"})
        self.assertEqual(r["status"],"HOLD_FIXTURE_REVIEW")
    def test_success_not_authority(self):
        r=diagnose(live=True,reader=listed,smoke=smoke,review=review)
        self.assertEqual(r["status"],"FIXTURE_CHAIN_ADVISORY_PASS")
        for key in ("native_queue_attached","production_deployed","apply_authorized","evidence_authenticated"):
            self.assertFalse(r[key])
    def test_error(self):
        def fail(_): raise OSError("offline")
        self.assertEqual(diagnose(reader=fail)["status"],"HOLD_DIAGNOSTIC_ERROR")

    def test_unique_reports(self):
        with tempfile.TemporaryDirectory() as folder:
            a=diagnose(reader=listed)
            b=diagnose(reader=listed)
            pa=save_report(a,folder)
            pb=save_report(b,folder)
            self.assertNotEqual(pa,pb)
            self.assertEqual(json.loads(pa.read_text()),a)
            self.assertIn("completed_at",a)
            with self.assertRaises(FileExistsError): save_report(a,folder)
            self.assertEqual(len(list(Path(folder).glob("*.json"))),2)
    def test_invalid_run_id(self):
        with tempfile.TemporaryDirectory() as folder:
            a=diagnose(reader=listed)
            a["run_id"]="../escape"
            with self.assertRaises(ValueError): save_report(a,folder)
