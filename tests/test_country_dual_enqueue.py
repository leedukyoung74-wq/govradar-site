import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import country_dual_enqueue as dual

def payload(day="2026-12-01",text="fixture"):
    return {"date":day,"d1":{"BE":{"asof":day,"summary":text}},
            "tr":{l:{"BE":{"s":text}} for l in dual.LANGS}}

class DualTests(unittest.TestCase):
    def test_new_batch(self):
        p,s=dual.select_pending(payload(),[])
        self.assertIn("BE",p["d1"])
        self.assertEqual(s["BE"],"READY_TO_ENQUEUE")
    def test_cross_agent_duplicate(self):
        p,s=dual.select_pending(payload(),[payload()])
        self.assertEqual(p["d1"],{})
        self.assertEqual(s["BE"],"ALREADY_QUEUED")
    def test_same_date_content_conflict(self):
        p,s=dual.select_pending(payload(),[payload(text="different")])
        self.assertEqual(p["d1"],{})
        self.assertEqual(s["BE"],"HOLD_SAME_DATE_CONFLICT")
    def test_same_date_translation_conflict(self):
        other=payload()
        other["tr"][dual.LANGS[0]]["BE"]["s"]="different translation"
        p,s=dual.select_pending(payload(),[other])
        self.assertEqual(p["d1"],{})
        self.assertEqual(s["BE"],"HOLD_SAME_DATE_CONFLICT")
    def test_newer_queued(self):
        p,s=dual.select_pending(payload(),[payload("2026-12-02")])
        self.assertEqual(p["d1"],{})
        self.assertEqual(s["BE"],"SKIPPED_NEWER_QUEUED")
    def test_older_queued(self):
        p,s=dual.select_pending(payload(),[payload("2026-11-30")])
        self.assertIn("BE",p["d1"])
        self.assertEqual(s["BE"],"READY_TO_ENQUEUE")
    def test_private_file_boundary(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            work=root/"private";work.mkdir()
            f=root/"outside.txt";f.write_text("fixture")
            with self.assertRaises(ValueError):dual.private_file(f,work)
    def test_missing_review_blocks_before_git(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);f=root/"input.txt";f.write_text("fixture")
            with patch.object(dual.intake,"private_root",return_value=root), patch.object(dual.intake,"assess",return_value=({"status":"HOLD_REVIEW"},{})), patch.object(dual,"git") as git:
                self.assertEqual(dual.main([str(f),"--private-dir",t,"--producer","chatgpt","--enqueue"]),2)
                git.assert_not_called()
    def test_default_audit_never_uses_git(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);f=root/"input.txt";f.write_text("fixture")
            with patch.object(dual.intake,"private_root",return_value=root), patch.object(dual.intake,"assess",return_value=({"status":"HOLD_REVIEW"},{})), patch.object(dual,"git") as git:
                self.assertEqual(dual.main([str(f),"--private-dir",t,"--producer","claude"]),0)
                git.assert_not_called()

if __name__=="__main__":
    unittest.main()
