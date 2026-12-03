"""Regression: Git config may run external code before AI review (NO DEPLOY)."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("wmm_git_hardening", ROOT / "tools" / "wmm_local_autocoder.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class GitExternalProcessGate(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "demo.py").write_text("ANSWER = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        self.commit()

    def commit(self):
        subprocess.run(["git", "-c", "user.name=QA", "-c", "user.email=qa@local.invalid",
                        "commit", "-qm", "checkpoint"], cwd=self.repo, check=True)

    def test_git_status_does_not_execute_fsmonitor(self):
        if os.name == "nt":
            self.assertEqual(M.git("status", "--porcelain", cwd=self.repo).strip(), "")
            return
        marker = self.root / "fsmonitor_executed"
        script = self.root / "monitor.sh"
        script.write_text("#!/bin/sh\necho ran >> " + str(marker) + "\n")
        script.chmod(0o755)
        subprocess.run(["git", "config", "core.fsmonitor", str(script)],
                       cwd=self.repo, check=True)
        self.assertEqual(M.git("status", "--porcelain", cwd=self.repo).strip(), "")
        self.assertFalse(marker.exists())

    def test_smudge_attribute_is_blocked_before_worktree(self):
        (self.repo / ".gitattributes").write_text("src/demo.py filter=custom\n")
        subprocess.run(["git", "add", ".gitattributes"], cwd=self.repo, check=True)
        self.commit()
        target = self.root / "new_worktree"
        with self.assertRaisesRegex(M.Blocked, "GIT_EXTERNAL_CHECKOUT_FILTER_DENIED"):
            M.prepare_workspace(self.repo, target, "WMM-GIT-GATE-001")
        self.assertFalse(target.exists())

    def test_regular_text_attribute_allows_worktree(self):
        (self.repo / ".gitattributes").write_text("*.py text eol=lf\n")
        subprocess.run(["git", "add", ".gitattributes"], cwd=self.repo, check=True)
        self.commit()
        target = self.root / "good_worktree"
        M.prepare_workspace(self.repo, target, "WMM-GIT-GATE-002")
        self.assertTrue((target / "src" / "demo.py").is_file())
