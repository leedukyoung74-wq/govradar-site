#!/usr/bin/env python3
"""A minimal LOCAL-only, privacy-minimized WMM 3-way status outbox.

No Gmail/Drive transmission, agent impersonation, command ingestion,
TURNKEY queue writes, scheduler, secrets, or network calls. A file here
does NOT certify PC execution or receipt by Claude/ChatGPT/Secretary.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import tempfile

SCHEMA = "WMM_3WAY_LOCAL_HEARTBEAT_V1"
FILE_NAME = "threeway_local_status.json"
_ALLOWED_WORKER = frozenset({
    "RUNNING", "IDLE", "STOPPED", "HOLD", "FAILED",
    "NOT_STARTED", "STOPPED_BY_OPERATOR",
})
_ALLOWED_REMOTE = frozenset({
    "OK", "NOT_CONFIGURED", "NOT_YET_POLLED",
    "HOLD", "BACKOFF", "ERROR", "FAILED",
})
_ALLOWED_COUNTS = frozenset({
    "QUEUED", "RUNNING", "HOLD", "HOLD_INTERRUPTED",
    "LOCAL_REVIEWED_TESTED", "LOCAL_REVIEWED_STATIC_ONLY",
    "CANCELLED_BEFORE_RUN", "CANCEL_REQUESTED_RUNNING",
})


def _enum(value, choices):
    return value if isinstance(value, str) and value in choices else "UNKNOWN"


def _utc(value):
    # Only an observed timezone-aware source timestamp may be included.
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed.astimezone(dt.timezone.utc).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError):
        return None


def sanitized_status(health: dict) -> dict:
    """Whitelist fields. NEVER serialize the untrusted raw health dictionary."""
    if not isinstance(health, dict):
        raise ValueError("HEALTH_NOT_OBJECT")
    counts = health.get("queue_counts")
    safe_counts = {}
    if isinstance(counts, dict):
        for key in sorted(_ALLOWED_COUNTS):
            val = counts.get(key)
            if type(val) is int and 0 <= val <= 1000000:
                safe_counts[key] = val
    core = {
        "schema": SCHEMA,
        "producer": "WMM_AUTOCODER_LOCAL_OBSERVATION",
        "observed_at_utc": _utc(health.get("checked_at_utc")),
        "worker_state": _enum(health.get("worker_state"), _ALLOWED_WORKER),
        "remote_poll_state": _enum(health.get("remote_poll_status"), _ALLOWED_REMOTE),
        "queue_counts": safe_counts,
        "native_turnkey_attached": False,
        "production_published": False,
        "transport": "LOCAL_FILE_ONLY",
        "delivery": "NOT_DELIVERED",
        "claude_ack": "UNVERIFIED",
        "secretary_ack": "UNVERIFIED",
        "chatgpt_ack": "UNVERIFIED",
        "pc_runtime_verified_by_cloud": False,
    }
    fingerprint = json.dumps(core, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    core["event_id"] = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    return core


def export_local_status(state: Path, health: dict) -> dict:
    """Atomically replace only the owned LOCAL outbox; never auto-send it."""
    state = Path(state)
    if state.is_symlink():
        raise ValueError("STATUS_STATE_IS_SYMLINK")
    if not state.is_dir():
        raise ValueError("STATUS_STATE_DIR_MISSING")
    path = state / FILE_NAME
    if path.is_symlink():
        raise ValueError("STATUS_OUTBOX_IS_SYMLINK")
    result = sanitized_status(health)
    fd, temp = tempfile.mkstemp(prefix=".wmm_3way_", suffix=".tmp", dir=str(state))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if path.is_symlink():
            raise ValueError("STATUS_OUTBOX_CHANGED_TO_SYMLINK")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return result
