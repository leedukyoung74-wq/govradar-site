#!/usr/bin/env python3
"""Offline audit of a consistent, standalone SQLite BACKUP of AutoCoder orders.

Never point this at a live WAL database. Use a trusted SQLite backup exported
by its operator, with no WAL/SHM/journal sidecars. This tool neither mutates
the ledger nor authorizes a replay, restart, queue migration or deployment.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys

from wmm_central_pilot_receipt_gate import unique_object
from wmm_central_recovery_gate import QUEUE_STATES

MAX_ROWS = 100_000
MAX_DB_BYTES = 128 * 1024 * 1024
MAX_PAYLOAD_BYTES = 32_768
ID_RE = re.compile(r"[A-Za-z0-9_-]{6,64}\Z")
SUCCESS_STATES = {"LOCAL_REVIEWED_TESTED", "LOCAL_REVIEWED_STATIC_ONLY"}
STARTED_STATES = SUCCESS_STATES | {"RUNNING", "HOLD", "HOLD_INTERRUPTED"}


def summary(errors, counts=None, rows=0):
    return {
        "status": "HOLD_LEDGER" if errors else "REPORTED_SNAPSHOT_CONSISTENT",
        "row_count_examined": rows,
        "state_counts": dict(sorted((counts or {}).items())),
        "issue_counts": dict(sorted(errors.items())),
        "live_worker_verified": False,
        "native_turnkey_verified": False,
        "may_replay": False,
        "may_restart": False,
        "may_migrate": False,
        "may_deploy": False,
        "contains_task_payload": False,
    }


def audit_rows(rows):
    counts, errors = Counter(), Counter()
    seen = set()
    n = 0
    for task, fingerprint, payload, state, attempts, report_present in rows:
        n += 1
        if n > MAX_ROWS:
            errors["ROW_LIMIT"] += 1
            break
        if not isinstance(task, str) or ID_RE.fullmatch(task) is None:
            errors["INVALID_TASK_ID"] += 1
        else:
            key = task.casefold()
            if key in seen:
                errors["DUPLICATE_OR_WINDOWS_CASE_ALIAS"] += 1
            seen.add(key)
        if not isinstance(state, str) or state not in QUEUE_STATES:
            errors["UNKNOWN_STATE"] += 1
        else:
            counts[state] += 1
        if type(attempts) is not int or not 0 <= attempts <= 1:
            errors["UNEXPECTED_ATTEMPT_COUNT"] += 1
        elif ((state in STARTED_STATES and attempts != 1)
              or (state in ("PENDING", "HOLD_CONFLICTING_REVISION") and attempts != 0)):
            errors["STATE_ATTEMPT_MISMATCH"] += 1
        if state in SUCCESS_STATES and report_present != 1:
            errors["MISSING_SUCCESS_REPORT_REFERENCE"] += 1
        if not isinstance(payload, str) or len(payload.encode("utf-8")) > MAX_PAYLOAD_BYTES:
            errors["INVALID_OR_OVERSIZED_PAYLOAD"] += 1
            continue
        try:
            order = json.loads(payload, object_pairs_hook=unique_object)
            if not isinstance(order, dict) or order.get("id") != task:
                errors["PAYLOAD_TASK_MISMATCH"] += 1
            canonical = json.dumps(order, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            if canonical != payload or hashlib.sha256(canonical.encode("utf-8")).hexdigest() != fingerprint:
                errors["FINGERPRINT_MISMATCH"] += 1
        except (ValueError, TypeError, RecursionError, UnicodeError):
            errors["INVALID_PAYLOAD_JSON"] += 1
    if counts["RUNNING"] > 1:
        errors["MULTIPLE_RUNNING"] += 1
    for state in ("HOLD", "HOLD_CONFLICTING_REVISION", "HOLD_INTERRUPTED"):
        if counts[state]:
            errors["UNRESOLVED_" + state] += counts[state]
    return summary(errors, counts, min(n, MAX_ROWS))


def audit_snapshot(path):
    try:
        path = Path(path).absolute()
        if (path.is_symlink() or not path.is_file()
                or not 0 < path.stat().st_size <= MAX_DB_BYTES
                or any(Path(str(path) + suffix).exists() or Path(str(path) + suffix).is_symlink()
                       for suffix in ("-wal", "-shm", "-journal"))):
            return summary(Counter({"UNSAFE_OR_NONSTANDALONE_SNAPSHOT": 1}))
        # immutable is safe ONLY for an operator-provided, stable SQLite backup.
        with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("SELECT type FROM sqlite_master WHERE name='orders'").fetchone() != ("table",):
                return summary(Counter({"ORDERS_TABLE_REQUIRED": 1}))
            rows = db.execute(
                "SELECT id, fingerprint, CASE WHEN length(CAST(payload AS BLOB)) <= ? "
                "THEN payload ELSE NULL END, state, attempts, "
                "CASE WHEN typeof(report)='text' AND length(report)>0 THEN 1 ELSE 0 END "
                "FROM orders LIMIT ?", (MAX_PAYLOAD_BYTES, MAX_ROWS + 1))
            return audit_rows(rows)
    except (OSError, sqlite3.Error, ValueError, TypeError, UnicodeError):
        return summary(Counter({"SNAPSHOT_READ_ERROR": 1}))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path, help="Standalone, stable SQLite backup, not a live DB")
    args = p.parse_args(argv)
    result = audit_snapshot(args.snapshot)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "REPORTED_SNAPSHOT_CONSISTENT" else 2


if __name__ == "__main__":
    sys.exit(main())
