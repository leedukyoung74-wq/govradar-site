"""WMM bounded self-repair E2E: actual isolated Git, synthetic models only."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("wmm_repair", ROOT / "tools" / "wmm_local_autocoder.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


class BoundedRepairTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.state = self.root / "state"
        git(self.repo, "init", "-q")
        (self.repo / "tools").mkdir()
        (self.repo / "tools" / "widget.py").write_text("ANSWER = 0\n", encoding="utf-8")
        git(self.repo, "add", "tools/widget.py")
        git(self.repo, "-c", "user.name=QA", "-c", "user.email=qa@localhost",
            "commit", "-qm", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")
        self.order = {"id": "WMM-REPAIR-TEST-001",
                      "instruction": "Make the answer equal to the integer 42 in the approved source.",
                      "allowed_files": ["tools/widget.py"], "test_mode": "static"}

    def model(self, candidates, review_choices=None, extra=None):
        counter = {"coder": 0, "reviewer": 0, "prompts": []}
        def reply(model, prompt, schema):
            if model == M.CODER:
                n = counter["coder"]
                counter["coder"] += 1
                counter["prompts"].append(prompt)
                candidate = candidates[min(n, len(candidates)-1)]
                return {"summary": "try", "edits": [
                    {"path": self.order["allowed_files"][0], "content": candidate}]}
            counter["reviewer"] += 1
            if extra:
                extra(counter)
            approvals = review_choices if review_choices is not None else [True]
            approved = approvals[min(counter["reviewer"]-1, len(approvals)-1)]
            return {"approved": approved, "reason": "Counterexample: answer must be forty-two"}
        return reply, counter

    def test_syntax_failure_is_automatically_repaired_with_new_review(self):
        model, calls = self.model(["def broken(:\n", "ANSWER = 42\n"])
        receipt = M.execute(self.order, self.repo, self.state, model_call=model, require_models=False)
        self.assertEqual(receipt["status"], "LOCAL_REVIEWED_STATIC_ONLY", receipt)
        self.assertEqual((calls["coder"],calls["reviewer"]), (2,1))
        self.assertEqual(receipt["auto_repair_corrections_used"], 1)
        self.assertEqual(receipt["auto_repair_history"][0]["reason"], "PYTHON_SYNTAX_ERROR")
        self.assertTrue(receipt["auto_repair_history"][0]["workspace_restored"])
        self.assertEqual((Path(receipt["worktree"])/"tools/widget.py").read_text(), "ANSWER = 42\n")
        self.assertEqual((self.repo/"tools/widget.py").read_text(), "ANSWER = 0\n")
        self.assertEqual(M.audit_local_commit(self.repo, self.state, self.order["id"])["result"],
                         "LOCAL_COMMIT_VERIFIED")
        self.assertIn("PYTHON_SYNTAX_ERROR", calls["prompts"][1])

    def test_reviewer_reject_then_revise_with_clean_reset(self):
        model, calls = self.model(["ANSWER = 7\n", "ANSWER = 42\n"], [False, True])
        receipt = M.execute(self.order, self.repo, self.state, model_call=model, require_models=False)
        self.assertEqual(receipt["status"], "LOCAL_REVIEWED_STATIC_ONLY", receipt)
        self.assertEqual((calls["coder"],calls["reviewer"]), (2,2))
        self.assertEqual(receipt["auto_repair_history"][0]["reason"],
                         "INDEPENDENT_REVIEW_REJECTED")
        self.assertEqual(receipt["auto_repair_corrections_used"], 1)
        self.assertTrue("ANSWER = 42" in (Path(receipt["worktree"])/"tools/widget.py").read_text())
        self.assertEqual(len(git(self.repo,"log","--oneline").splitlines()),1)
        self.assertEqual(M.audit_local_commit(self.repo,self.state,self.order["id"])["result"],
                         "LOCAL_COMMIT_VERIFIED")

    def test_repair_budget_is_exactly_two_no_infinite_regeneration(self):
        model, calls = self.model(["def broken(:\n"])
        receipt = M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(receipt["status"],"HOLD")
        self.assertEqual(receipt["block_reason"],"PYTHON_SYNTAX_ERROR:tools/widget.py")
        self.assertEqual(calls["coder"],3)
        self.assertEqual(calls["reviewer"],0)
        self.assertEqual(len(receipt["auto_repair_history"]),2)
        self.assertNotIn("commit",receipt)
        self.assertEqual(git(self.repo,"rev-parse","HEAD"),self.base)

    def test_unapproved_path_cannot_be_autorepaired_or_committed(self):
        calls={"coder":0}
        def bad(model,prompt,schema):
            calls["coder"]+=1
            return {"edits":[{"path":"../secret.txt","content":"never"}]}
        receipt=M.execute(self.order,self.repo,self.state,model_call=bad,require_models=False)
        self.assertEqual(receipt["status"],"HOLD")
        self.assertEqual(receipt["block_reason"],"UNAPPROVED_EDIT_PATH")
        self.assertEqual(calls["coder"],1)
        self.assertEqual(receipt["auto_repair_history"],[])

    def test_unauthorized_extra_file_during_review_prevents_retry(self):
        def extra(counter):
            if counter["reviewer"]==1:
                workspace=self.state/"workspaces"/self.order["id"]
                (workspace/"tools"/"unauthorized.py").write_text("ALARM=1\n")
        model,calls=self.model(["ANSWER = 7\n","ANSWER = 42\n"],[False,True],extra)
        receipt=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(receipt["status"],"HOLD")
        self.assertEqual(receipt["block_reason"],"AUTOREPAIR_UNAPPROVED_FILE_CHANGE")
        self.assertEqual(calls["coder"],1)
        self.assertNotIn("commit",receipt)

    def test_cancel_between_attempts_does_not_regenerate(self):
        model,calls=self.model(["def broken(:\n","ANSWER = 42\n"])
        real_restore=M.restore_isolated_attempt
        def cancel_after_restore(*args, **kwargs):
            real_restore(*args,**kwargs)
            M.json_dump(M.cancellation_path(self.state,self.order["id"]),
                        {"schema":"WMM_CANCEL_V1","task":self.order["id"],
                         "cancelled":True,"requested_at_utc":M.now()})
        with patch.object(M,"restore_isolated_attempt",side_effect=cancel_after_restore):
            receipt=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(receipt["status"],"HOLD")
        self.assertEqual(receipt["block_reason"],"USER_CANCELLED_JOB")
        self.assertEqual(calls["coder"],1)

    def test_new_file_repair_removes_previous_untracked_file(self):
        self.order["allowed_files"]=["tests/test_future.py"]
        model,calls=self.model(["def broken(:\n", "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertEqual(2+2,4)\n"])
        receipt=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(receipt["status"],"LOCAL_REVIEWED_STATIC_ONLY",receipt)
        self.assertEqual(calls["coder"],2)
        self.assertEqual(receipt["changed_files"],["tests/test_future.py"])
        self.assertEqual(M.audit_local_commit(self.repo,self.state,self.order["id"])["result"],
                         "LOCAL_COMMIT_VERIFIED")

    def test_static_repair_does_not_repeat_failed_unsandboxed_unittest(self):
        (self.repo/"tests").mkdir()
        (self.repo/"tests"/"test_failure.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n"
            "    def test_broken(self): self.assertEqual(1,2)\n")
        git(self.repo,"add","tests/test_failure.py")
        git(self.repo,"-c","user.name=QA","-c","user.email=qa@localhost","commit","-qm","test")
        self.order["test_mode"]="unittest"
        model,calls=self.model(["ANSWER = 42\n"])
        receipt=M.execute(self.order,self.repo,self.state,model_call=model,require_models=False)
        self.assertEqual(receipt["status"],"HOLD")
        self.assertEqual(receipt["block_reason"],"UNITTEST_FAILED")
        self.assertEqual((calls["coder"],calls["reviewer"]),(1,1))
        self.assertEqual(receipt["auto_repair_corrections_used"],0)
        self.assertEqual(receipt["auto_repair_history"],[])
        self.assertNotIn("commit",receipt)


if __name__ == "__main__":
    unittest.main()

class RecoveryClassificationTests(unittest.TestCase):
    def test_code_quality_exhaustion_escalates_to_human_review(self):
        self.assertEqual(M.recovery_disposition("PYTHON_SYNTAX_ERROR:tools/file.py"),
                         "HOLD_AUTOREPAIR_EXHAUSTED")
        self.assertEqual(M.recovery_disposition("INDEPENDENT_REVIEW_REJECTED"),
                         "HOLD_AUTOREPAIR_EXHAUSTED")

    def test_security_or_external_failure_never_claims_auto_recovery(self):
        self.assertEqual(M.recovery_disposition("SECRET_PRIVATE_KEY_DETECTED"),
                         "QUARANTINE_SECURITY_MANUAL_REVIEW")
        self.assertEqual(M.recovery_disposition("GITHUB_HTTP_STATUS_429"),
                         "HOLD_EXTERNAL_DEPENDENCY_MANUAL_RETRY")
        self.assertEqual(M.recovery_disposition("UNITTEST_FAILED"),
                         "HOLD_UNSANDBOXED_TEST_OR_MUTATION")

    def test_failure_alert_is_private_and_has_no_source_snippets(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp)
            report={"task":"WMM-REPAIR-ALERT1", "status":"HOLD",
                    "block_reason":"SECRET_PRIVATE_KEY_DETECTED: fake private credentials",
                    "raw_source":"DO_NOT_EXPORT", "auto_repair_history":[{"attempt":1}]}
            M.record_failure_alert(state, report)
            alert=json.loads((state/"alerts"/"WMM-REPAIR-ALERT1.json").read_text())
            self.assertEqual(alert["auto_fix_attempts"],1)
            self.assertTrue(alert["manual_review_required"])
            self.assertFalse(alert["production_deployed"])
            self.assertEqual(alert["disposition"],"QUARANTINE_SECURITY_MANUAL_REVIEW")
            self.assertNotIn("DO_NOT_EXPORT", json.dumps(alert))
            self.assertNotIn("fake private credentials", json.dumps(alert))

    def test_success_never_writes_a_failure_alert(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp)
            M.record_failure_alert(state,{"task":"WMM-REPAIR-SUCCEED","status":"LOCAL_REVIEWED_STATIC_ONLY"})
            self.assertFalse((state/"alerts").exists())

class FailureQueueAlertTests(unittest.TestCase):
    setUp = BoundedRepairTests.setUp
    def test_once_failure_writes_local_alert_and_holds_db_state(self):
        db=M.db_connect(self.state)
        try:
            M.submit(db,self.order)
            with patch.object(M,"execute",return_value={"task":self.order["id"],
                      "status":"HOLD","block_reason":"INDEPENDENT_REVIEW_REJECTED",
                      "auto_repair_history":[{"attempt":1},{"attempt":2}]}):
                report=M.once(db,self.repo,self.state)
            self.assertEqual(report["status"],"HOLD")
            self.assertEqual(db.execute("SELECT state FROM orders WHERE id=?",(self.order["id"],)).fetchone()[0],"HOLD")
            alert=json.loads((self.state/"alerts"/(self.order["id"]+".json")).read_text())
            self.assertEqual(alert["auto_fix_attempts"],2)
            self.assertEqual(alert["disposition"],"HOLD_AUTOREPAIR_EXHAUSTED")
        finally:
            db.close()

    def test_once_success_leaves_no_failed_alert(self):
        db=M.db_connect(self.state)
        try:
            M.submit(db,self.order)
            with patch.object(M,"execute",return_value={"task":self.order["id"],
                      "status":"LOCAL_REVIEWED_STATIC_ONLY"}):
                report=M.once(db,self.repo,self.state)
            self.assertEqual(report["status"],"LOCAL_REVIEWED_STATIC_ONLY")
            self.assertFalse((self.state/"alerts").exists())
        finally:
            db.close()
