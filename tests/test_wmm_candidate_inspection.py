import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_candidate_inspection import inspect_candidate,digest
P="tools/sample.py"
BASE="def answer():\n    return 1\n"
CAND="def answer():\n    return 2\n"
def check(candidate=CAND,**kw):
    args={"path":P,"baseline":BASE,"candidate":candidate,"allowed_paths":[P],
          "expected_baseline_sha256":digest(BASE)}
    args.update(kw)
    return inspect_candidate(**args)
class CandidateTests(unittest.TestCase):
    def test_valid_diff_not_approval(self):
        r=check()
        self.assertEqual(r["status"],"STATIC_CANDIDATE_INSPECTED")
        self.assertFalse(r["apply_authorized"])
        self.assertFalse(r["tests_executed"])
        self.assertEqual(r["changed_lines"],2)
    def test_path_scope(self):
        for p in ("../tools/sample.py","tools/../secret.py","tests/test_a.py",".github/workflows/a.py","C:/tools/a.py","tools/a\\b.py"):
            with self.assertRaises(ValueError): check(path=p,allowed_paths=[p])
        with self.assertRaises(ValueError): check(allowed_paths=[])
    def test_hash_mismatch(self):
        with self.assertRaises(ValueError): check(expected_baseline_sha256="a"*64)
    def test_no_change(self):
        for x in (BASE,BASE+"# comment\n"):
            with self.assertRaises(ValueError): check(x)
    def test_invalid_source(self):
        for x in ("","\x00","x"*128001):
            with self.assertRaises(ValueError): check(x)
        with self.assertRaises(SyntaxError): check("def broken(")
    def test_removed_symbol(self):
        self.assertEqual(check("def other():\n    return 2\n")["status"],"HOLD_SYMBOL_REMOVAL")
    def test_large_patch(self):
        with self.assertRaises(ValueError): check(CAND+"\n"+"x=1\n"*201)
    def test_hashes(self):
        r=check()
        self.assertEqual(r["candidate_sha256"],digest(CAND))
        self.assertEqual(r["diff_sha256"],digest(r["diff"]))
