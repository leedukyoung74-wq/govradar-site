"""Offline central pilot receipt policy tests. No live AI or machine attestation."""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "tools" / "wmm_central_pilot_receipt_gate.py"
spec = importlib.util.spec_from_file_location("pilot_gate", path)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class CentralPilotReceiptGateTest(unittest.TestCase):
    now = datetime(2026, 12, 3, 4, tzinfo=timezone.utc)

    def fixture(self):
        return {
            **{k: True for k in gate.TRUE_FIELDS},
            **{k: False for k in gate.FALSE_FIELDS},
            "schema": gate.SCHEMA, "task": gate.TASK, "status": gate.READY,
            "captured_at_utc": self.now.isoformat(),
            "evidence_caveat": gate.CAVEAT,
            "model_names_reported": dict(gate.MODELS),
            "engine_version_reported": "0.10.2", "report_sha256": "a" * 64,
            "commit_sha": "b" * 40, "test_level": "LOCAL_REVIEWED_STATIC_ONLY",
        }

    def check(self, obj):
        return gate.validate(json.dumps(obj).encode(), self.now)

    def test_valid_receipt_never_authorizes_operation(self):
        d = self.check(self.fixture())
        self.assertEqual(d["status"], "SELF_REPORTED_EVIDENCE_REVIEW_REQUIRED")
        for k in ("independent_attestation", "operational_approval", "may_close_issue", "may_deploy"):
            self.assertIs(d[k], False)

    def test_false_and_numeric_evidence(self):
        for field in gate.TRUE_FIELDS:
            for value in (False, 1, "true", None):
                with self.subTest(field=field, value=value):
                    d = self.fixture()
                    d[field] = value
                    self.assertEqual(self.check(d)["status"], "HOLD")

    def test_unsupported_claims(self):
        for field in gate.FALSE_FIELDS:
            with self.subTest(field=field):
                d = self.fixture()
                d[field] = True
                self.assertEqual(self.check(d)["status"], "HOLD")

    def test_missing_or_private_extra_fields(self):
        for field in self.fixture():
            d = self.fixture()
            del d[field]
            self.assertEqual(self.check(d)["status"], "HOLD")
        d = self.fixture()
        d["private_path"] = "SECRET"
        result = self.check(d)
        self.assertEqual(result["status"], "HOLD")
        self.assertNotIn("SECRET", json.dumps(result))

    def test_model_version_test_and_task_mismatch(self):
        for field, value in (
            ("model_names_reported", {"coder": "fake", "reviewer": "fake"}),
            ("engine_version_reported", "999.0"),
            ("test_level", "LOCAL_REVIEWED_TESTED"),
            ("task", "GH-000999"), ("status", "HOLD_NO_VERIFIABLE_PILOT"),
            ("schema", "unknown"), ("evidence_caveat", "attested"),
        ):
            with self.subTest(field=field):
                d = self.fixture()
                d[field] = value
                self.assertEqual(self.check(d)["status"], "HOLD")

    def test_invalid_digests(self):
        for field in ("report_sha256", "commit_sha"):
            for val in ("0" * len(self.fixture()[field]), "abc", 123, "X" * 64):
                d = self.fixture()
                d[field] = val
                self.assertEqual(self.check(d)["status"], "HOLD")

    def test_time_bounds(self):
        for val in (
            (self.now - timedelta(hours=73)).isoformat(),
            (self.now + timedelta(minutes=6)).isoformat(),
            "not-a-date", "2026-12-03T04:00:00", 123,
        ):
            d = self.fixture()
            d["captured_at_utc"] = val
            self.assertEqual(self.check(d)["status"], "HOLD")

    def test_invalid_and_oversized_json(self):
        for raw in (b"", b"{}", b"[]", b"\xff", b"x" * (gate.MAX_BYTES + 1),
                    b'{"task":"GH-000487","task":"GH-000999"}'):
            self.assertEqual(gate.validate(raw, self.now)["status"], "HOLD")

    def test_nested_duplicate_rejected(self):
        raw = json.dumps(self.fixture()).replace('"coder":', '"coder": "fake", "coder":', 1)
        self.assertEqual(gate.validate(raw.encode(), self.now)["status"], "HOLD")

    def test_utf8_bom_accepted(self):
        raw = json.dumps(self.fixture()).encode("utf-8-sig")
        self.assertEqual(gate.validate(raw, self.now)["status"], "SELF_REPORTED_EVIDENCE_REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
