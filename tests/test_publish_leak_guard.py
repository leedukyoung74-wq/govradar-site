"""Offline secret scan regression using only a fake sentinel."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"tools/leak_check.sh"
KEY="fixture-only-secret-not-a-real-key"

class PublishLeakGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.public=self.root/"public"
        self.public.mkdir()
        (self.public/"safe.html").write_text("ordinary public data")
    def run_scan(self,*paths,key=KEY):
        return subprocess.run(["bash",str(SCRIPT),*map(str,paths)],
            env={**os.environ,"CI":"true","WMM_LEAK_KEY":key},
            capture_output=True,text=True)
    def test_clean_candidate(self):
        self.assertEqual(self.run_scan(self.public).returncode,0)
    def test_secret_across_chunk_boundary(self):
        (self.public/"binary").write_bytes(b"x"*65530+KEY.encode())
        p=self.run_scan(self.public)
        self.assertNotEqual(p.returncode,0)
        self.assertIn("secret value found",p.stdout)
        self.assertNotIn(KEY,p.stdout+p.stderr)
    def test_missing_key_or_target_blocks(self):
        self.assertNotEqual(self.run_scan(self.public,key="").returncode,0)
        self.assertNotEqual(self.run_scan(self.root/"missing").returncode,0)
        self.assertNotEqual(self.run_scan().returncode,0)
    def test_private_directory_and_symlink_block(self):
        (self.public/"private").mkdir()
        self.assertNotEqual(self.run_scan(self.public).returncode,0)
        (self.public/"private").rmdir()
        (self.public/"link").symlink_to(self.root/"missing")
        self.assertNotEqual(self.run_scan(self.public).returncode,0)
    def test_unsupported_file_blocks(self):
        os.mkfifo(self.public/"fifo")
        self.assertNotEqual(self.run_scan(self.public).returncode,0)

if __name__=="__main__":
    unittest.main()
