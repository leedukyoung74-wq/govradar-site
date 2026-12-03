import sys
import unittest
import tempfile
import subprocess
import zipfile
import hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from wmm_diagnostic_package import build, MODULES, launcher
class PackageTests(unittest.TestCase):
    def test_pack_committed_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def git(*a): return subprocess.check_output(["git",*a],cwd=root,text=True).strip()
            git("init","-q")
            git("config","user.email","fixture@example.invalid")
            git("config","user.name","Fixture")
            (root/"tools").mkdir()
            for name in MODULES: (root/"tools"/name).write_text("x=1\n")
            git("add",".");git("commit","-qm","fixture")
            sha=git("rev-parse","HEAD")
            (root/"tools"/MODULES[0]).write_text("x=2\n")
            dest=root/"package.zip"
            manifest=build(root,dest,sha)
            self.assertEqual(manifest["source_commit"],sha)
            self.assertFalse(manifest["installer"])
            with zipfile.ZipFile(dest) as z:
                for name,h in manifest["files"].items():
                    self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),h)
                self.assertEqual(z.read("tools/"+MODULES[0]),b"x=1\n")
            with self.assertRaises(FileExistsError): build(root,dest,sha)
            with self.assertRaises(ValueError): build(root,root/"bad.zip","a"*40)
    def test_launchers(self):
        self.assertNotIn("--run-local-trial",launcher(False))
        self.assertIn("--run-local-trial",launcher(True))
        self.assertIn("--save-report",launcher(True))
        self.assertTrue(launcher(True).startswith("@echo off\r\n"))
        self.assertNotIn(r"\r\n",launcher(True))
        self.assertIn(r"tools\wmm_local_diagnostic.py",launcher(True))
        self.assertNotIn(".json.tmp",launcher(True))
