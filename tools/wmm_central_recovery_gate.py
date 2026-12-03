#!/usr/bin/env python3
"""Read-only recovery triage for the v0.10.2 fallback worker, never a launcher."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from wmm_central_pilot_receipt_gate import unique_object

MAX_BYTES = 32768
VERSION = "0.10.2"
REPO = "leedukyoung74-wq/govradar-site"
QUEUE_STATES = frozenset({"PENDING", "RUNNING", "HOLD", "HOLD_CANCELLED",
                         "HOLD_CONFLICTING_REVISION", "HOLD_INTERRUPTED",
                         "LOCAL_REVIEWED_TESTED", "LOCAL_REVIEWED_STATIC_ONLY"})


def result(status, action):
    return {"status": status, "recommended_action": action,
            "auto_restart_authorized": False, "auto_replay_authorized": False,
            "native_queue_verified": False, "production_deploy_authorized": False,
            "evidence_independently_attested": False}


def age_seconds(value, now):
    if not isinstance(value, str):
        raise ValueError("TIMESTAMP_REQUIRED")
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.utcoffset() is None:
        raise ValueError("TIMEZONE_REQUIRED")
    age = (now - d).total_seconds()
    if age < -300:
        raise ValueError("FUTURE_TIMESTAMP")
    return max(0, age)


def classify(data, now=None, interval_seconds=240):
    now = now or datetime.now(timezone.utc)
    if type(interval_seconds) is not int or not 10 <= interval_seconds <= 3600:
        return result("HOLD_INVALID_INTERVAL", "CHECK_CONFIG")
    if not isinstance(data, dict):
        return result("HOLD_NO_HEALTH", "COLLECT_LOCAL_HEALTH")
    if data.get("worker_state") == "NOT_STARTED":
        return result("HOLD_NOT_STARTED", "CHECK_NATIVE_QUEUE_AND_PC")
    if data.get("schema") != "WMM_AUTOCODER_HEALTH_V010" or data.get("engine") != VERSION:
        return result("HOLD_SCHEMA_OR_VERSION", "VERIFY_REVIEWED_ENGINE")
    if any(data.get(k) is not False for k in
           ("native_turnkey_attached", "remote_pushed", "production_published")):
        return result("HOLD_UNSUPPORTED_CLAIM", "MANUAL_SCOPE_AUDIT")
    counts = data.get("queue_counts")
    if not isinstance(counts, dict) or any(
            k not in QUEUE_STATES or type(v) is not int or v < 0
            for k, v in counts.items()):
        return result("HOLD_INVALID_COUNTS", "READ_QUEUE_LEDGER")
    try:
        age = age_seconds(data.get("checked_at_utc"), now)
    except (TypeError, ValueError, OverflowError):
        return result("HOLD_BAD_HEARTBEAT", "CHECK_CLOCK_AND_LOCAL_HEALTH")
    if age > max(660, interval_seconds * 3):
        return result("HOLD_STALE_HEARTBEAT", "CHECK_PROCESS_AND_OS_LOCK_DO_NOT_RESTART")
    if data.get("worker_state") != "RUNNING":
        return result("HOLD_NOT_RUNNING", "CHECK_STOP_OR_FAILURE_AND_NATIVE_QUEUE")
    if data.get("worker_lock_held") is not True:
        return result("HOLD_LOCK_UNVERIFIED", "RUN_LOCAL_HEALTH_COMMAND_NOT_RAW_FILE")
    if counts.get("RUNNING", 0) > 1:
        return result("HOLD_MULTIPLE_RUNNING", "AUDIT_SINGLE_WORKER_QUEUE_NO_RESTART")
    if counts.get("HOLD_CONFLICTING_REVISION", 0):
        return result("HOLD_CONFLICTING_REVISION", "REVALIDATE_APPROVAL_NO_REPLAY")
    if counts.get("HOLD_INTERRUPTED", 0):
        return result("HOLD_INTERRUPTED_WORK", "AUDIT_COMMIT_AND_APPROVAL_NO_REPLAY")
    source = data.get("github_source")
    if source != REPO:
        return result("HOLD_REMOTE_INTAKE_NOT_CONFIGURED", "CHECK_APPROVED_REPO")
    if data.get("remote_poll_status") != "OK":
        return result("HOLD_REMOTE_INTAKE", "HONOR_EXISTING_WORKER_BACKOFF")
    try:
        if age_seconds(data.get("remote_checked_at_utc"), now) > 900:
            return result("HOLD_STALE_REMOTE_POLL", "CHECK_REMOTE_INTAKE_NO_EXTRA_POLL")
    except (TypeError, ValueError, OverflowError):
        return result("HOLD_BAD_REMOTE_TIMESTAMP", "CHECK_CLOCK_AND_REMOTE_RECEIPT")
    if data.get("worker_and_github_ingest_healthy") is not True:
        return result("HOLD_INCONSISTENT_HEALTH", "RUN_LOCAL_HEALTH_COMMAND")
    if counts.get("HOLD", 0):
        return result("HOLD_TASK_FAILURES", "REVIEW_HELD_TASKS_NO_REPLAY")
    return result("REPORTED_HEALTHY_FALLBACK_ONLY", "MONITOR_EXISTING_WORKER")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("health", type=Path)
    parser.add_argument("--interval", type=int, default=240)
    args = parser.parse_args(argv)
    try:
        if args.health.is_symlink() or not args.health.is_file():
            raise ValueError("UNSAFE_OR_MISSING")
        with args.health.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if not 0 < len(raw) <= MAX_BYTES:
            raise ValueError("SIZE")
        doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
        outcome = classify(doc, interval_seconds=args.interval)
    except (OSError, ValueError, UnicodeError, RecursionError):
        outcome = result("HOLD_UNREADABLE_HEALTH", "COLLECT_LOCAL_HEALTH")
    print(json.dumps(outcome, sort_keys=True))
    return 0 if outcome["status"] == "REPORTED_HEALTHY_FALLBACK_ONLY" else 2


if __name__ == "__main__":
    sys.exit(main())
