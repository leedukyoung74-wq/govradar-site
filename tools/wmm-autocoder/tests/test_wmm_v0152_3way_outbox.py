"""Offline smoke tests: local status is NOT 3-party remote delivery."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import wmm_three_way_status as W
import wmm_local_autocoder as M


class ThreeWayLocalOutbox(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="wmm-3way-")
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)

    def sample(self):
        return {
            "checked_at_utc": "2026-12-05T03:42:00+00:00",
            "worker_state": "RUNNING",
            "remote_poll_status": "OK",
            "queue_counts": {"QUEUED": 2, "RUNNING": 1},
            "last_task": "PRIVATE_CUSTOMER_NAME",
            "remote_error": "bearer secret_123/Users/private/filename",
            "repo": "C:/Users/Somebody/private",
            "credentials": {"token": "DONT_LEAK"},
        }

    def test_no_sensitive_source_fields_emitted(self):
        out = W.export_local_status(self.root, self.sample())
        serialized = (self.root / W.FILE_NAME).read_text(encoding="utf-8")
        for secret in ("PRIVATE_CUSTOMER_NAME", "secret_123", "Somebody", "DONT_LEAK", "bearer", "last_task", "remote_error", "repo"):
            self.assertNotIn(secret, serialized)
        self.assertEqual(out["delivery"], "NOT_DELIVERED")
        self.assertFalse(out["pc_runtime_verified_by_cloud"])
        self.assertEqual(out["native_turnkey_attached"], False)
        self.assertEqual(out["claude_ack"], "UNVERIFIED")
        self.assertEqual(out["secretary_ack"], "UNVERIFIED")
        self.assertEqual(out["chatgpt_ack"], "UNVERIFIED")

    def test_event_id_idempotent_for_same_observation(self):
        one = W.export_local_status(self.root, self.sample())
        two = W.export_local_status(self.root, self.sample())
        self.assertEqual(one["event_id"], two["event_id"])
        self.assertEqual(len(one["event_id"]), 64)

    def test_source_time_must_have_real_timezone(self):
        h = self.sample()
        h["checked_at_utc"] = "2026-12-05 11:00:00"
        self.assertIsNone(W.sanitized_status(h)["observed_at_utc"])
        h["checked_at_utc"] = "not a date"
        self.assertIsNone(W.sanitized_status(h)["observed_at_utc"])

    def test_unknown_status_and_fake_queue_counts_never_leak(self):
        h = self.sample()
        h["worker_state"] = "AUTH_SECRET_123"
        h["remote_poll_status"] = "TOKEN_456"
        h["queue_counts"] = {"CUSTOMER": 999, "QUEUED": -3, "RUNNING": True, "HOLD": 4}
        out = W.sanitized_status(h)
        self.assertEqual(out["worker_state"], "UNKNOWN")
        self.assertEqual(out["remote_poll_state"], "UNKNOWN")
        self.assertEqual(out["queue_counts"], {"HOLD": 4})

    def test_symlink_outbox_is_fail_closed(self):
        outside = self.root.parent / (self.root.name + "_never_write")
        try:
            (self.root / W.FILE_NAME).symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable in this Windows environment")
        with self.assertRaisesRegex(ValueError, "SYMLINK"):
            W.export_local_status(self.root, self.sample())
        self.assertFalse(outside.exists())

    def test_missing_state_dir_refuses_write(self):
        with self.assertRaisesRegex(ValueError, "DIR_MISSING"):
            W.export_local_status(self.root / "missing", self.sample())

    def test_engine_health_writes_local_only_outbox(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE orders(state TEXT)")
        db.executemany("INSERT INTO orders VALUES(?)", [("QUEUED",), ("RUNNING",)])
        result = M.write_health(db, self.root, "RUNNING", remote_error="PASSWORD_DO_NOT_COPY")
        out = json.loads((self.root / W.FILE_NAME).read_text(encoding="utf-8"))
        self.assertEqual(result["three_way_export"], "LOCAL_ONLY_NOT_DELIVERED")
        self.assertEqual(out["queue_counts"], {"QUEUED": 1, "RUNNING": 1})
        self.assertNotIn("PASSWORD_DO_NOT_COPY", json.dumps(out))

    def test_failed_export_never_claims_connected(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE orders(state TEXT)")
        with patch.object(W, "export_local_status", side_effect=OSError("simulated disk full")):
            result = M.write_health(db, self.root, "RUNNING")
        self.assertEqual(result["three_way_export"], "HOLD_LOCAL_EXPORT")
        self.assertEqual(result["three_way_export_reason"], "OSError")
        self.assertFalse((self.root / W.FILE_NAME).exists())


if __name__ == "__main__":
    unittest.main()
