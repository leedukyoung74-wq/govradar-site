import sys
import tempfile
import json
import hashlib
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_local_diagnostic import diagnose, save_report, package_identity, PACKAGE_FILES, MODEL, REVIEWER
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

    def test_package_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            files={}
            for name in PACKAGE_FILES:
                p=root/name
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b"fixture")
                files[name]=hashlib.sha256(b"fixture").hexdigest()
            m={"schema":"WMM_DIAGNOSTIC_PACKAGE_V1","source_commit":"a"*40,
               "installer":False,"native_queue_attached":False,"production_deployed":False,
               "files":files}
            mp=root/"manifest.json"
            mp.write_text(json.dumps(m))
            info=package_identity(root)
            self.assertEqual(info["source_commit"],"a"*40)
            self.assertEqual(info["package_files_checked"],10)
            self.assertFalse(info["publisher_authenticated"])
            (root/"README.txt").write_text("modified")
            with self.assertRaises(ValueError): package_identity(root)
            (root/"README.txt").write_bytes(b"fixture")
            m["files"]["../escape"]="a"*64
            mp.write_text(json.dumps(m))
            with self.assertRaises(ValueError): package_identity(root)
    def test_missing_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(OSError): package_identity(folder)

    def test_legacy_models_do_not_satisfy_new_profile(self):
        def legacy(_):
            return {"models":[{"id":"qwen2.5-coder:3b"},{"id":"llama3.2:3b"}]}
        r=diagnose(live=True,reader=legacy,smoke=lambda _:self.fail("legacy call"),review=lambda _:self.fail("legacy review"))
        self.assertEqual(r["status"],"HOLD_REQUIRED_MODELS")
        self.assertEqual(r["steps"][0]["missing"],sorted([MODEL,REVIEWER]))
        self.assertEqual(r["evaluation_models"],{"coder":"qwen2.5-coder:1.5b","reviewer":"granite3.3:2b"})
        self.assertIs(r["commercial_approved"],False)
