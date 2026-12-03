"""Regression: Git commit must not launch an external signer (NO DEPLOY)."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "wmm_signing_guard", ROOT / "tools" / "wmm_local_autocoder.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class GitSigningGate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
        M.git("add", "src/a.py", cwd=self.repo)
        M.git("-c", "user.name=Tester", "-c", "user.email=test@localhost",
              "commit", "-m", "init", cwd=self.repo)
        (self.repo / "src" / "a.py").write_text("x = 2\n", encoding="utf-8")
        M.git("add", "src/a.py", cwd=self.repo)

    def gitconfig(self, key, value):
        subprocess.run(["git", "config", key, value], cwd=self.repo, check=True)

    def commit(self):
        M.git("-c", "user.name=WMM Local AutoCoder",
              "-c", "user.email=wmm-autocoder@localhost",
              "commit", "-m", "WMM local review test", cwd=self.repo)

    def test_unsigned_commit_succeeds_with_missing_gpg_binary(self):
        self.gitconfig("commit.gpgSign", "true")
        self.gitconfig("gpg.program", "WMM_NONEXISTENT_GPG_CANNOT_RUN")
        self.commit()
        self.assertEqual(M.git("show", "-s", "--format=%s", "HEAD",
                               cwd=self.repo).strip(), "WMM local review test")

    def test_signing_config_is_not_mutated(self):
        self.gitconfig("commit.gpgSign", "true")
        self.gitconfig("gpg.program", "WMM_NONEXISTENT_GPG_CANNOT_RUN")
        self.commit()
        saved = subprocess.run(["git", "config", "--get", "commit.gpgSign"],
                               cwd=self.repo, check=True,
                               capture_output=True, text=True)
        self.assertEqual(saved.stdout.strip(), "true")

    def test_external_gpg_program_marker_not_executed(self):
        marker = self.root / "gpg_executed"
        script = self.root / ("evil-gpg.cmd" if os.name == "nt" else "evil-gpg.sh")
        if os.name == "nt":
            script.write_text('@echo off\r\necho invoked > "' +
                              str(marker) + '"\r\nexit /b 1\r\n')
        else:
            script.write_text("#!/bin/sh\necho invoked > " + str(marker) +
                              "\nexit 1\n")
            script.chmod(0o755)
        self.gitconfig("commit.gpgSign", "true")
        self.gitconfig("gpg.program", str(script))
        self.commit()
        self.assertFalse(marker.exists())
