"""WMM v0.12 transient Ollama outage and Git source-drift regression."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from urllib import error

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("wmm_v012", ROOT / "tools" / "wmm_local_autocoder.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def transient():
    try:
        raise error.URLError("temporary local connection interruption")
    except error.URLError as cause:
        raise M.Blocked("OLLAMA_CALL_FAILED:URLError") from cause


class TransientRetries(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.state = Path(t.name) / "state"
        self.evidence = {}
        self.calls = []

    def run_model(self, fn, delays=None):
        return M.invoke_local_model_with_retry(fn, M.CODER, "private prompt", {},
                    self.state, "WMM-V012-RETRY", self.evidence,
                    sleep=(delays.append if delays is not None else lambda _: None))

    def test_transient_twice_then_success(self):
        def fn(*args):
            self.calls.append(1)
            if len(self.calls) < 3:
                transient()
            return {"ok": True}
        delays = []
        self.assertTrue(self.run_model(fn, delays)["ok"])
        self.assertEqual(delays, [1, 2])
        self.assertEqual(len(self.calls), 3)
        self.assertNotIn("private prompt", str(self.evidence))

    def test_bounded_retries_exhausted(self):
        def fn(*args):
            self.calls.append(1)
            transient()
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_TRANSIENT_RETRY_EXHAUSTED"):
            self.run_model(fn)
        self.assertEqual(len(self.calls), 3)
        self.assertTrue(self.evidence["model_transport_retry_exhausted"])

    def test_invalid_json_not_retried(self):
        def fn(*args):
            self.calls.append(1)
            raise M.Blocked("OLLAMA_INVALID_JSON")
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_INVALID_JSON"):
            self.run_model(fn)
        self.assertEqual(len(self.calls), 1)

    def test_model_identity_change_not_retried(self):
        def fn(*args):
            self.calls.append(1)
            raise M.Blocked("OLLAMA_MODEL_CHANGED")
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_MODEL_CHANGED"):
            self.run_model(fn)
        self.assertEqual(len(self.calls), 1)

    def test_http_error_not_retried(self):
        def fn(*args):
            self.calls.append(1)
            try:
                raise error.HTTPError("http://127.0.0.1:11434/api/generate", 401,
                                      "denied", {}, None)
            except error.HTTPError as cause:
                raise M.Blocked("OLLAMA_CALL_FAILED:HTTPError") from cause
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_CALL_FAILED:HTTPError"):
            self.run_model(fn)
        self.assertEqual(len(self.calls), 1)

    def test_user_cancel_stops_next_attempt(self):
        def fn(*args):
            self.calls.append(1)
            transient()
        def cancel(_):
            M.json_dump(M.cancellation_path(self.state, "WMM-V012-RETRY"),
                        {"task": "WMM-V012-RETRY", "cancelled": True})
        with self.assertRaisesRegex(M.Blocked, "USER_CANCELLED_JOB"):
            M.invoke_local_model_with_retry(fn, M.CODER, "secret", {}, self.state,
                                          "WMM-V012-RETRY", self.evidence, sleep=cancel)
        self.assertEqual(len(self.calls), 1)


class PinnedSourceTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.state = self.root / "state"
        git(self.repo, "init", "-q")
        (self.repo / "tools").mkdir()
        (self.repo / "tools" / "answer.py").write_text("ANSWER = 0\n")
        git(self.repo, "add", ".")
        self.commit("initial")
        self.base = git(self.repo, "rev-parse", "HEAD")
        self.order = {"id": "WMM-V012-PIN", "instruction": "Set the answer to 42.",
                      "allowed_files": ["tools/answer.py"], "test_mode": "static"}

    def commit(self, title):
        git(self.repo, "-c", "user.name=Tester", "-c",
            "user.email=test@local.invalid", "commit", "-qm", title)

    def advance(self):
        (self.repo / "tools" / "new.py").write_text("NEW = 1\n")
        git(self.repo, "add", "tools/new.py")
        self.commit("different process advanced source")

    def test_pinned_worktree_preserves_initial_commit(self):
        self.advance()
        space = self.root / "workspace"
        M.prepare_workspace(self.repo, space, "WMM-V012-PINNED",
                            extra_paths=["tools/answer.py"], base_sha=self.base)
        self.assertEqual(git(space, "rev-parse", "HEAD"), self.base)
        self.assertFalse((space / "tools" / "new.py").exists())

    def test_non_sha_base_rejected_without_checkout(self):
        space = self.root / "bad"
        with self.assertRaisesRegex(M.Blocked, "WORKTREE_INVALID_BASE_COMMIT"):
            M.prepare_workspace(self.repo, space, "WMM-V012-INVALID", base_sha="HEAD")
        self.assertFalse(space.exists())

    def test_source_changes_during_ai_review_holds(self):
        def model(tag, prompt, schema):
            if tag == M.CODER:
                return {"summary": "fix", "edits": [
                    {"path": "tools/answer.py", "content": "ANSWER = 42\n"}]}
            self.advance()
            return {"approved": True, "reason": "fine"}
        r = M.execute(self.order, self.repo, self.state, model_call=model, require_models=False)
        self.assertEqual(r["status"], "HOLD", r)
        self.assertEqual(r["block_reason"], "SOURCE_REPOSITORY_HEAD_CHANGED")
        self.assertNotIn("commit", r)
        self.assertEqual(M.recovery_disposition(r["block_reason"]),
                         "HOLD_SOURCE_DRIFT_MANUAL_REBASE")

    def test_transient_then_valid_change_commits_exactly_once(self):
        calls = {"coder": 0, "reviewer": 0}
        def model(tag, prompt, schema):
            if tag == M.CODER:
                calls["coder"] += 1
                if calls["coder"] == 1:
                    transient()
                return {"summary": "fix", "edits": [
                    {"path": "tools/answer.py", "content": "ANSWER = 42\n"}]}
            calls["reviewer"] += 1
            return {"approved": True, "reason": "good"}
        with patch.object(M.time, "sleep", return_value=None):
            r = M.execute(self.order, self.repo, self.state, model_call=model, require_models=False)
        self.assertEqual(r["status"], "LOCAL_REVIEWED_STATIC_ONLY", r)
        self.assertEqual((calls["coder"], calls["reviewer"]), (2, 1))
        self.assertEqual(len(r["model_transport_retries"]), 1)
        self.assertEqual(M.audit_local_commit(self.repo, self.state, self.order["id"])["result"],
                         "LOCAL_COMMIT_VERIFIED")

    def test_transient_exhaustion_has_no_local_commit(self):
        calls = []
        def model(*args):
            calls.append(1)
            transient()
        with patch.object(M.time, "sleep", return_value=None):
            r = M.execute(self.order, self.repo, self.state, model_call=model, require_models=False)
        self.assertEqual(r["status"], "HOLD")
        self.assertEqual(r["block_reason"], "OLLAMA_TRANSIENT_RETRY_EXHAUSTED")
        self.assertNotIn("commit", r)
        self.assertEqual(len(calls), 3)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), self.base)
        self.assertTrue(r["model_transport_retry_exhausted"])


if __name__ == "__main__":
    unittest.main()
