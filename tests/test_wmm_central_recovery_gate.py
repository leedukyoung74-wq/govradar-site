"""Offline recovery policy tests: never execute, restart, or replay a worker."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import wmm_central_recovery_gate as g


class RecoveryGateTests(unittest.TestCase):
    now = datetime(2026, 12, 3, 4, tzinfo=timezone.utc)

    def fixture(self):
        return {
            "schema": "WMM_AUTOCODER_HEALTH_V010", "engine": "0.10.2",
            "worker_state": "RUNNING", "worker_lock_held": True,
            "worker_and_github_ingest_healthy": True,
            "checked_at_utc": self.now.isoformat(), "queue_counts": {"PENDING": 3},
            "native_turnkey_attached": False, "remote_pushed": False,
            "production_published": False, "github_source": g.REPO,
            "remote_poll_status": "OK", "remote_checked_at_utc": self.now.isoformat(),
        }

    def check(self, expected, **changes):
        d = self.fixture()
        d.update(changes)
        v = g.classify(d, self.now)
        self.assertEqual(v["status"], expected)
        for key in ("auto_restart_authorized", "auto_replay_authorized",
                    "native_queue_verified", "production_deploy_authorized",
                    "evidence_independently_attested"):
            self.assertIs(v[key], False)

    def test_reported_healthy_is_not_approval(self):
        self.check("REPORTED_HEALTHY_FALLBACK_ONLY")

    def test_old_future_and_naive_heartbeat(self):
        self.check("HOLD_STALE_HEARTBEAT", checked_at_utc=(self.now - timedelta(seconds=721)).isoformat())
        self.check("HOLD_BAD_HEARTBEAT", checked_at_utc=(self.now + timedelta(seconds=301)).isoformat())
        self.check("HOLD_BAD_HEARTBEAT", checked_at_utc="2026-12-03T04:00:00")

    def test_missing_os_lock(self):
        for value in (False, None, 1, "true"):
            self.check("HOLD_LOCK_UNVERIFIED", worker_lock_held=value)

    def test_interrupted_not_replayed(self):
        self.check("HOLD_INTERRUPTED_WORK", queue_counts={"HOLD_INTERRUPTED": 1})

    def test_remote_outage_and_stale(self):
        self.check("HOLD_REMOTE_INTAKE", remote_poll_status="HOLD")
        self.check("HOLD_STALE_REMOTE_POLL", remote_checked_at_utc=(self.now - timedelta(seconds=901)).isoformat())
        self.check("HOLD_BAD_REMOTE_TIMESTAMP", remote_checked_at_utc=None)

    def test_wrong_scope(self):
        self.check("HOLD_UNSUPPORTED_CLAIM", native_turnkey_attached=True)
        self.check("HOLD_UNSUPPORTED_CLAIM", production_published=True)
        self.check("HOLD_REMOTE_INTAKE_NOT_CONFIGURED", github_source="other/repo")

    def test_inconsistent_status(self):
        self.check("HOLD_NOT_RUNNING", worker_state="FAILED")
        self.check("HOLD_INCONSISTENT_HEALTH", worker_and_github_ingest_healthy=False)

    def test_wrong_version_counts_and_interval(self):
        self.check("HOLD_SCHEMA_OR_VERSION", engine="other")
        for count in (-1, True, "1"):
            self.check("HOLD_INVALID_COUNTS", queue_counts={"RUNNING": count})
        self.assertEqual(g.classify(self.fixture(), self.now, 0)["status"], "HOLD_INVALID_INTERVAL")

    def test_single_worker_invariant(self):
        self.check("HOLD_MULTIPLE_RUNNING", queue_counts={"RUNNING": 2})
        self.check("REPORTED_HEALTHY_FALLBACK_ONLY", queue_counts={"RUNNING": 1})

    def test_revision_conflicts_and_failed_jobs(self):
        self.check("HOLD_CONFLICTING_REVISION", queue_counts={"HOLD_CONFLICTING_REVISION": 1})
        self.check("HOLD_TASK_FAILURES", queue_counts={"HOLD": 1})

    def test_unknown_state_rejected(self):
        self.check("HOLD_INVALID_COUNTS", queue_counts={"SUCCESS": 1})

    def test_terminal_cancel_and_review_are_not_failures(self):
        self.check("REPORTED_HEALTHY_FALLBACK_ONLY",
                   queue_counts={"HOLD_CANCELLED": 1, "LOCAL_REVIEWED_STATIC_ONLY": 2,
                                 "LOCAL_REVIEWED_TESTED": 1})

    def test_missing_state(self):
        self.assertEqual(g.classify(None, self.now)["status"], "HOLD_NO_HEALTH")
        self.assertEqual(g.classify({"worker_state": "NOT_STARTED"}, self.now)["status"], "HOLD_NOT_STARTED")


if __name__ == "__main__":
    unittest.main()
