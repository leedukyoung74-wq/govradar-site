"""Fail-closed autonomous recovery: local transient error only; Git base pinning."""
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


class TransientModelRetries(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "state"
        self.calls = []
        self.record = {}

    @staticmethod
    def transient():
        try:
            raise error.URLError("temporary local connection interruption")
        except error.URLError as cause:
            raise M.Blocked("OLLAMA_CALL_FAILED:URLError") from cause

    def test_coder_network_drop_then_success_with_bounded_backoff(self):
        def model(*args):
            self.calls.append(args[0])
            if len(self.calls) < 3:
                self.transient()
            return {"ok": True}
        delays = []
        value = M.invoke_local_model_with_retry(
            model, M.CODER, "private prompt", {}, self.state,
            "WMM-RETRY-TEST", self.record, sleep=delays.append)
        self.assertEqual(value, {"ok": True})
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(delays, [1, 2])
        self.assertEqual(len(self.record["model_transport_retries"]), 2)
        self.assertNotIn("private prompt", str(self.record))

    def test_reviewer_transient_exhausted_holds_not_pretends_success(self):
        def model(*args):
            self.calls.append(args[0]); self.transient()
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_TRANSIENT_RETRY_EXHAUSTED"):
            M.invoke_local_model_with_retry(model, M.REVIEWER, "private", {},
                                            self.state, "WMM-RETRY-TEST", self.record,
                                            sleep=lambda _: None)
        self.assertEqual(len(self.calls), 3)
        self.assertTrue(self.record["model_transport_retry_exhausted"])
        self.assertEqual(M.recovery_disposition("OLLAMA_TRANSIENT_RETRY_EXHAUSTED"),
                         "HOLD_EXTERNAL_DEPENDENCY_MANUAL_RETRY")

    def test_malformed_model_output_is_not_retried(self):
        def model(*args):
            self.calls.append(args[0]); raise M.Blocked("OLLAMA_INVALID_JSON")
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_INVALID_JSON"):
            M.invoke_local_model_with_retry(model, M.CODER, "private", {},
                                            self.state, "WMM-RETRY-TEST", self.record,
                                            sleep=lambda _: self.fail("should not sleep"))
        self.assertEqual(len(self.calls), 1)

    def test_identity_failure_is_not_retried(self):
        def model(*args):
            self.calls.append(args[0]); raise M.Blocked("OLLAMA_MODEL_CHANGED")
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_MODEL_CHANGED"):
            M.invoke_local_model_with_retry(model, M.CODER, "private", {},
                                            self.state, "WMM-RETRY-TEST", self.record,
                                            sleep=lambda _: self.fail("should not sleep"))
        self.assertEqual(len(self.calls), 1)

    def test_http_auth_or_server_error_not_retried(self):
        def model(*args):
            self.calls.append(args[0])
            try:
                raise error.HTTPError("http://127.0.0.1:11434/api/generate", 401,
                                      "blocked", {}, None)
            except error.HTTPError as cause:
                raise M.Blocked("OLLAMA_CALL_FAILED:HTTPError") from cause
        with self.assertRaisesRegex(M.Blocked, "OLLAMA_CALL_FAILED:HTTPError"):
            M.invoke_local_model_with_retry(model, M.CODER, "private", {},
                                            self.state, "WMM-RETRY-TEST", self.record,
                                            sleep=lambda _: self.fail("should not sleep"))
        self.assertEqual(len(self.calls), 1)

    def test_cancel_after_first_transport_error_prevents_any_retry(self):
        def model(*args):
            self.calls.append(args[0]); self.transient()
        def cancel(_):
            M.json_dump(M.cancellation_path(self.state, "WMM-RETRY-TEST"),
                        {"task":"WMM-RETRY-TEST", "cancelled":True})
        with self.assertRaisesRegex(M.Blocked, "USER_CANCELLED_JOB"):
            M.invoke_local_model_with_retry(model, M.CODER, "private", {},
                                            self.state, "WMM-RETRY-TEST", self.record,
                                            sleep=cancel)
        self.assertEqual(len(self.calls), 1)


class SourcePinning(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.state = self.root / "state"
        git(self.repo, "init", "-q")
        (self.repo / "tools").mkdir()
        (self.repo / "tools" / "answer.py").write_text("ANSWER = 0\n")
        git(self.repo, "add", "tools/answer.py")
        self.commit("initial")
        self.old = git(self.repo, "rev-parse", "HEAD")
        self.order={"id":"WMM-V012-SOURCE-TEST", "instruction":"Set answer to 42.",
                    "allowed_files":["tools/answer.py"], "test_mode":"static"}

    def commit(self, msg):
        git(self.repo, "-c", "user.name=QA", "-c", "user.email=qa@local.invalid", "commit", "-qm", msg)

    def advance_source(self):
        (self.repo / "tools" / "unrelated.py").write_text("LATER = True\n")
        git(self.repo, "add", "tools/unrelated.py")
        self.commit("other process advanced HEAD")
        return git(self.repo, "rev-parse", "HEAD")

    def test_worktree_pins_exact_source_sha_when_repo_head_moves(self):
        self.advance_source()
        target=self.state / "workspaces" / self.order["id"]
        M.prepare_workspace(self.repo,target,self.order["id"],
                            extra_paths=self.order["allowed_files"],base_sha=self.old)
        self.assertEqual(git(target,"rev-parse","HEAD"),self.old)
        self.assertFalse((target/"tools"/"unrelated.py").exists())
        self.assertNotEqual(git(self.repo,"rev-parse","HEAD"),self.old)

    def test_invalid_base_commit_refused_before_creating_workspace(self):
        target=self.state / "bad"
        with self.assertRaisesRegex(M.Blocked,"WORKTREE_INVALID_BASE_COMMIT"):
            M.prepare_workspace(self.repo,target,"WMM-BAD-BASE",base_sha="HEAD")
        self.assertFalse(target.exists())

    def test_source_repo_changes_during_coding_cannot_commit_stale_patch(self):
        calls={"coder":0,"reviewer":0}
        def model(tag, prompt, schema):
            if tag==M.CODER:
                calls["coder"]+=1
                return {"summary":"fix","edits":[{"path":"tools/answer.py","content":"ANSWER = 42\n"}]}
            calls["reviewer"]+=1
            self.advance_source()
            return {"approved":True,"reason":"static syntax looks fine"}
        r=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(r["status"],"HOLD",r)
        self.assertEqual(r["block_reason"],"SOURCE_REPOSITORY_HEAD_CHANGED")
        self.assertNotIn("commit",r)
        self.assertEqual(M.recovery_disposition(r["block_reason"]),"HOLD_SOURCE_DRIFT_MANUAL_REBASE")
        self.assertEqual((calls["coder"],calls["reviewer"]),(1,1))
        self.assertEqual(git(self.repo,"log","-1","--format=%s"),"other process advanced HEAD")

    def test_synthetic_model_transient_in_execute_recovers_without_new_workspace(self):
        calls={"coder":0,"reviewer":0}
        def model(tag,prompt,schema):
            if tag==M.CODER:
                calls["coder"]+=1
                if calls["coder"]==1:
                    TransientModelRetries.transient()
                return {"summary":"fix","edits":[{"path":"tools/answer.py","content":"ANSWER = 42\n"}]}
            calls["reviewer"]+=1
            return {"approved":True,"reason":"syntax and scope accepted"}
        with patch.object(M.time,"sleep",return_value=None):
            r=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(r["status"],"LOCAL_REVIEWED_STATIC_ONLY",r)
        self.assertEqual(len(r["model_transport_retries"]),1)
        self.assertEqual((calls["coder"],calls["reviewer"]),(2,1))
        self.assertEqual(M.audit_local_commit(self.repo,self.state,self.order["id"])["result"],"LOCAL_COMMIT_VERIFIED")

    def test_synthetic_model_transport_exhaustion_never_commits(self):
        calls=0
        def model(*args):
            nonlocal calls
            calls+=1
            TransientModelRetries.transient()
        with patch.object(M.time,"sleep",return_value=None):
            r=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(r["status"],"HOLD")
        self.assertEqual(r["block_reason"],"OLLAMA_TRANSIENT_RETRY_EXHAUSTED")
        self.assertNotIn("commit",r)
        self.assertEqual(calls,3)
        self.assertEqual(git(self.repo,"rev-parse","HEAD"),self.old)
        self.assertTrue(r["model_transport_retry_exhausted"])


if __name__ == '__main__':
    unittest.main()
