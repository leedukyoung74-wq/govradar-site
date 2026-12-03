"""Regression: no simulated AI or forged git result is a verified PC pilot."""
import importlib.util
import json
from pathlib import Path
import tempfile
from unittest import TestCase, mock

SRC = Path(__file__).resolve().parents[1] / "tools" / "export_first_pilot_receipt.py"
spec = importlib.util.spec_from_file_location("wmm_pilot_receipt", SRC)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class PilotReceiptTest(TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.state = self.root / "state"
        self.state.mkdir()
        self.engine = self.root / "engine.py"
        self.engine.write_text("# mock audit only\n")

    def fixture(self):
        (self.state / "reports").mkdir(exist_ok=True)
        report = {"task": M.TASK_ID, "status": "LOCAL_REVIEWED_STATIC_ONLY",
                  "model_backend": "ollama_local", "coder_model_called": True,
                  "reviewer_model_called": True, "coder_model": "coder:1b",
                  "reviewer_model": "reviewer:2b", "engine_version": "0.10.2",
                  "commit": "a" * 40, "remote_pushed": False,
                  "production_published": False, "private_text": "NEVER_EXPORT"}
        (self.state / "reports" / (M.TASK_ID + ".json")).write_text(json.dumps(report))
        (self.state / "local_model_probe.json").write_text(json.dumps({
            "engine": "0.10.2", "local_inference_only": True,
            "results": [{"model": "coder:1b", "inference_ok": True},
                        {"model": "reviewer:2b", "inference_ok": True}]}))
        (self.state / "pc-config.json").write_text(json.dumps({"repo": str(self.state)}))
        (self.state / ".git").mkdir(exist_ok=True)
        return report

    def test_missing_report_holds_without_git_invocation(self):
        with mock.patch.object(M, "audit_local_git") as audit:
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "HOLD_NO_VERIFIABLE_PILOT")
        audit.assert_not_called()

    def test_mock_model_backend_holds(self):
        d = self.fixture()
        d["model_backend"] = "offline_test_double"
        (self.state / "reports" / (M.TASK_ID + ".json")).write_text(json.dumps(d))
        with mock.patch.object(M, "audit_local_git") as audit:
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "HOLD_NO_VERIFIABLE_PILOT")
        audit.assert_not_called()

    def test_wrong_probe_model_holds(self):
        self.fixture()
        p = self.state / "local_model_probe.json"
        d = json.loads(p.read_text())
        d["results"][0]["model"] = "unknown-model"
        p.write_text(json.dumps(d))
        with mock.patch.object(M, "audit_local_git") as audit:
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "HOLD_NO_VERIFIABLE_PILOT")
        audit.assert_not_called()

    def test_failed_git_audit_holds(self):
        self.fixture()
        with mock.patch.object(M, "audit_local_git", side_effect=ValueError("GIT_AUDIT_NONZERO")):
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "HOLD_NO_VERIFIABLE_PILOT")
        self.assertFalse(r["local_git_commit_audit"])

    def test_valid_local_record_only_not_independently_attested(self):
        self.fixture()
        verified = {"task": M.TASK_ID, "result": "LOCAL_COMMIT_VERIFIED",
                    "commit": "a" * 40, "code_review_recorded": True,
                    "model_backend_reported_not_attested": "ollama_local",
                    "test_level": "LOCAL_REVIEWED_STATIC_ONLY"}
        with mock.patch.object(M, "audit_local_git", return_value=verified):
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "LOCAL_PILOT_RECEIPT_READY_UNATTESTED")
        self.assertTrue(r["local_git_commit_audit"])
        self.assertFalse(r["model_identity_cryptographically_attested"])
        self.assertFalse(r["contains_source_or_diff"])
        self.assertNotIn("NEVER_EXPORT", json.dumps(r))
        self.assertNotIn(str(self.state), json.dumps(r))

    def test_windows_powershell_utf8_bom_config_is_accepted(self):
        self.fixture()
        config = self.state / "pc-config.json"
        config.write_text(config.read_text(encoding="utf-8"), encoding="utf-8-sig")
        verified = {"task": M.TASK_ID, "result": "LOCAL_COMMIT_VERIFIED",
                    "commit": "a" * 40, "code_review_recorded": True,
                    "model_backend_reported_not_attested": "ollama_local",
                    "test_level": "LOCAL_REVIEWED_STATIC_ONLY"}
        with mock.patch.object(M, "audit_local_git", return_value=verified):
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "LOCAL_PILOT_RECEIPT_READY_UNATTESTED")

    def test_symlinked_report_holds_without_symlink_privileges(self):
        self.fixture()
        path = self.state / "reports" / (M.TASK_ID + ".json")
        real_symlink = Path.is_symlink
        with mock.patch.object(Path, "is_symlink", autospec=True,
                               side_effect=lambda x: x == path or real_symlink(x)):
            r = M.create_receipt(self.state, self.engine)
        self.assertEqual(r["status"], "HOLD_NO_VERIFIABLE_PILOT")
