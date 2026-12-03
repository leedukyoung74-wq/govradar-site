"""V0.2 regression: reviewed bytes, issue revisions, feed pagination, execution consent."""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

FILE = Path(__file__).resolve().parents[1] / "tools" / "wmm_local_autocoder.py"
spec = importlib.util.spec_from_file_location("wmm_autocoder_v02", FILE)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


class WorkerGuards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "tools").mkdir()
        (self.repo / "tests").mkdir()
        (self.repo / "tools/demo.py").write_text("ANSWER = 1\n", encoding="utf-8")
        (self.repo / "tests/test_demo.py").write_text(
            "import unittest\nclass Demo(unittest.TestCase):\n"
            "    def test_math(self): self.assertEqual(2+2,4)\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "-c", "user.name=QA", "-c", "user.email=qa@localhost", "commit", "-qm", "seed")
        self.state = self.root / "state"
        self.order = {"id": "WMM-VERIFIED-001", "instruction": "Set the ANSWER constant from one to forty two.",
                      "allowed_files": ["tools/demo.py"], "test_mode": "unittest"}

    def tearDown(self):
        git(self.repo, "worktree", "prune")
        self.temp.cleanup()

    @staticmethod
    def models(model, prompt, schema):
        if model == M.CODER:
            return {"summary": "updated", "edits": [{"path": "tools/demo.py", "content": "ANSWER = 42\n"}]}
        return {"approved": True, "reason": "Reviewed new code and file scope"}

    def test_test_mutates_staged_file_fails_and_never_commits(self):
        original = subprocess.run
        def process(cmd, **kwargs):
            if isinstance(cmd, list) and cmd[:3] == [sys.executable, "-m", "unittest"]:
                (Path(kwargs["cwd"]) / "tools/demo.py").write_text("ANSWER = 999\n", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="Ran 1 test in 0.001s\n\nOK\n")
            return original(cmd, **kwargs)
        with patch.object(M.subprocess, "run", side_effect=process):
            evidence = M.execute(self.order, self.repo, self.state, model_call=self.models, require_models=False)
        self.assertEqual(evidence["status"], "HOLD")
        self.assertEqual(evidence["block_reason"], "POST_TEST_CODE_MUTATION")
        self.assertNotIn("commit", evidence)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), evidence["base_sha"])

    def test_success_report_distinguishes_fake_model_from_real_ollama(self):
        result = M.execute(self.order, self.repo, self.state, model_call=self.models, require_models=False)
        self.assertEqual(result["status"], "LOCAL_REVIEWED_TESTED")
        self.assertEqual(result["model_backend"], "offline_test_double")
        self.assertTrue(result["coder_model_called"])
        self.assertTrue(result["reviewer_model_called"])
        self.assertEqual(git(Path(result["worktree"]), "status", "--porcelain"), "")
        names = git(Path(result["worktree"]), "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD")
        self.assertEqual(names, "tools/demo.py")

    def test_unittest_needs_local_opt_in_not_just_github_approval(self):
        db = M.db_connect(self.state)
        try:
            self.assertEqual(M.submit(db, self.order), "QUEUED")
            receipt = M.once(db, self.repo, self.state)
            self.assertEqual(receipt["status"], "HOLD")
            self.assertIn("UNITTEST_REQUIRES_LOCAL_OPT_IN", receipt["block_reason"])
            self.assertEqual(db.execute("SELECT state FROM orders").fetchone()[0], "HOLD")
            self.assertFalse((self.state / "workspaces").exists())
        finally:
            db.close()

    def test_revision_conflict_quarantines_pending_task(self):
        db = M.db_connect(self.state)
        try:
            self.assertEqual(M.submit(db, self.order), "QUEUED")
            revised = dict(self.order, instruction="New approved instruction: set ANSWER to 99.")
            self.assertEqual(M.submit(db, revised), "HOLD_CONFLICTING_REVISION")
            self.assertEqual(db.execute("SELECT state FROM orders").fetchone()[0], "HOLD_CONFLICTING_REVISION")
            self.assertIsNone(M.claim(db))
        finally:
            db.close()

    def test_duplicate_unchanged_revision_remains_pending(self):
        db = M.db_connect(self.state)
        try:
            self.assertEqual(M.submit(db, self.order), "QUEUED")
            self.assertEqual(M.submit(db, self.order), "DUPLICATE")
            self.assertEqual(M.claim(db)[0], self.order["id"])
        finally:
            db.close()

    def test_github_lookalike_origin_is_rejected_without_network_call(self):
        git(self.repo, "remote", "add", "origin", "https://github.com/malicious/leedukyoung74-wq/govradar-site.git")
        db = M.db_connect(self.state)
        try:
            with patch.object(M.request, "urlopen") as get:
                with self.assertRaisesRegex(M.Blocked, "GITHUB_ORIGIN_MISMATCH"):
                    M.ingest_github_issues(db, self.repo, "leedukyoung74-wq/govradar-site")
                get.assert_not_called()
        finally:
            db.close()

    def test_github_issue_pagination_recovers_second_page_order(self):
        git(self.repo, "remote", "add", "origin", "https://github.com/leedukyoung74-wq/govradar-site.git")
        stub = {"title": "[UNRELATED] placeholder", "number": 1, "user": {"login": "other"}}
        payload = {"schema": "WMM_LOCAL_WORKORDER_V1", "approved": True, "order": self.order}
        actual = {"number": 487, "state": "open", "html_url": "https://github.com/leedukyoung74-wq/govradar-site/issues/487", "title": "[WMM-AUTOCODE] QA second page",
                  "user": {"login": "leedukyoung74-wq"}, "body": json.dumps(payload)}
        urls = []
        def get(req, timeout):
            urls.append(req.full_url)
            return [stub]*100 if len(urls)==1 else [actual]
        db = M.db_connect(self.state)
        try:
            with patch.object(M, "fetch_github_json", side_effect=lambda url: get(type("Req",(),{"full_url":url})(), 15)):
                stats = M.ingest_github_issues(db, self.repo, "leedukyoung74-wq/govradar-site")
            self.assertEqual(stats, {"queued": 1, "conflicts": 0})
            self.assertEqual(M.claim(db)[0], "GH-000487")
            self.assertEqual(len(urls), 2)
            self.assertIn("page=2", urls[1])
        finally:
            db.close()

    def test_github_changed_issue_body_quarantines_old_work(self):
        git(self.repo, "remote", "add", "origin", "https://github.com/leedukyoung74-wq/govradar-site.git")
        record = {"schema": "WMM_LOCAL_WORKORDER_V1", "approved": True, "order": self.order}
        issue = {"number": 487, "state": "open", "html_url": "https://github.com/leedukyoung74-wq/govradar-site/issues/487", "title": "[WMM-AUTOCODE] QA pilot", "user": {"login": "leedukyoung74-wq"}}
        db = M.db_connect(self.state)
        try:
            original = io.BytesIO(json.dumps([{**issue,"body":json.dumps(record)}]).encode())
            with patch.object(M, "fetch_github_json", return_value=json.loads(original.getvalue())):
                self.assertEqual(M.ingest_github_issues(db, self.repo, "leedukyoung74-wq/govradar-site")["queued"], 1)
            record["order"]["instruction"] = "Now perform a different task than the original."
            edited = io.BytesIO(json.dumps([{**issue,"body":json.dumps(record)}]).encode())
            with patch.object(M, "fetch_github_json", return_value=json.loads(edited.getvalue())):
                self.assertEqual(M.ingest_github_issues(db, self.repo, "leedukyoung74-wq/govradar-site")["conflicts"],1)
            self.assertIsNone(M.claim(db))
        finally:
            db.close()

    def test_model_generated_private_key_is_not_staged(self):
        payload = "-----BEGIN PRIVATE KEY-----\nFAKE_SECRET\n-----END PRIVATE KEY-----\n"
        def proposed(model, prompt, schema):
            return {"summary": "unsafe", "edits": [{"path": "tools/demo.py", "content": payload}]}
        order = dict(self.order, id="WMM-SECRET-001")
        report = M.execute(order, self.repo, self.state, model_call=proposed, require_models=False)
        self.assertEqual(report["status"], "HOLD")
        self.assertEqual(report["block_reason"], "SECRET_PRIVATE_KEY_DETECTED")
        self.assertNotIn("commit", report)

    def test_git_hooks_in_repo_are_disabled_for_worker(self):
        hooks = self.repo / ".git" / "hooks"
        hooks.mkdir(exist_ok=True)
        trap = self.root / "HOOK_RAN.txt"
        precommit = hooks / "pre-commit"
        precommit.write_text("#!/bin/sh\necho executed > '" + str(trap) + "'\nexit 12\n", encoding="utf-8")
        precommit.chmod(0o755)
        result = M.execute(self.order, self.repo, self.state, model_call=self.models, require_models=False)
        self.assertEqual(result["status"], "LOCAL_REVIEWED_TESTED", result)
        self.assertFalse(trap.exists(), "Git hooks are disabled even when repository hooks are executable")

    def test_test_subprocess_does_not_inherit_cloud_tokens(self):
        env = {}
        realrun = subprocess.run
        def record(cmd, **kwargs):
            if isinstance(cmd, list) and cmd[:3] == [sys.executable, "-m", "unittest"]:
                env.update(kwargs.get("env") or {})
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="Ran 1 test in 0.001s\n\nOK\n")
            return realrun(cmd, **kwargs)
        with patch.dict("os.environ", {"OPENAI_API_KEY": "FAKE_NONLIVE_KEY", "GITHUB_TOKEN": "FAKE_NONLIVE_TOKEN"}), \
             patch.object(M.subprocess, "run", side_effect=record):
            report = M.execute(self.order, self.repo, self.state, model_call=self.models, require_models=False)
        self.assertEqual(report["status"], "LOCAL_REVIEWED_TESTED")
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertEqual(env.get("PYTHONDONTWRITEBYTECODE"), "1")

    def test_workspace_capacity_is_bounded(self):
        workspaces = self.state / "workspaces"
        workspaces.mkdir(parents=True)
        for i in range(M.MAX_WORKSPACES):
            (workspaces / f"old-{i}").mkdir()
        with self.assertRaisesRegex(M.Blocked, "WORKSPACE_LIMIT"):
            M.execute(self.order, self.repo, self.state, model_call=self.models, require_models=False)
        self.assertEqual(git(self.repo, "branch", "--list", "wmm-auto/*"), "")

    def test_git_remote_is_read_only_never_pushes_even_if_git_origin_configured(self):
        git(self.repo, "remote", "add", "origin", "https://github.com/leedukyoung74-wq/govradar-site.git")
        result = M.execute(self.order, self.repo, self.state, model_call=self.models, require_models=False)
        self.assertEqual(result["status"], "LOCAL_REVIEWED_TESTED")
        self.assertFalse(result["remote_pushed"])
        self.assertFalse(result["production_published"])


if __name__ == "__main__":
    unittest.main()
