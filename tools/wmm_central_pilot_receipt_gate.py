#!/usr/bin/env python3
"""Offline central intake gate for GH-000487. Never attest or authorize a deployment."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
import sys
from pathlib import Path

MAX_BYTES = 16384
TASK = "GH-000487"
SCHEMA = "WMM_LOCAL_PILOT_RECEIPT_V1"
TRUE_FIELDS = ("observed_host_is_windows", "local_git_commit_audit",
               "both_model_calls_recorded", "two_model_probe_recorded")
FALSE_FIELDS = ("model_identity_cryptographically_attested",
                "publisher_identity_verified", "native_turnkey_queue_attached",
                "remote_pushed", "production_deployed", "contains_source_or_diff")
CAVEAT = "Local self-reported evidence, not independent remote attestation"
READY = "LOCAL_PILOT_RECEIPT_READY_UNATTESTED"
MODELS = {"coder": "qwen2.5-coder:1.5b", "reviewer": "granite3.3:2b"}
FIELDS = set(TRUE_FIELDS + FALSE_FIELDS) | {
    "schema", "task", "captured_at_utc", "status", "evidence_caveat",
    "model_names_reported", "engine_version_reported", "report_sha256",
    "commit_sha", "test_level",
}


def decision(reason=None):
    return {
        "task": TASK,
        "status": "HOLD" if reason else "SELF_REPORTED_EVIDENCE_REVIEW_REQUIRED",
        "reason": reason or "STRUCTURE_AND_POLICY_ONLY",
        "independent_attestation": False,
        "operational_approval": False,
        "may_close_issue": False,
        "may_deploy": False,
    }


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("DUPLICATE_JSON_KEY")
        obj[key] = value
    return obj


def validate(raw, now=None):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        return decision("EMPTY_OR_OVERSIZED")
    try:
        obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
    except (ValueError, UnicodeError, RecursionError):
        return decision("INVALID_OR_AMBIGUOUS_JSON")
    if not isinstance(obj, dict):
        return decision("OBJECT_REQUIRED")
    if obj.get("schema") != SCHEMA or obj.get("task") != TASK:
        return decision("WRONG_SCHEMA_OR_TASK")
    if obj.get("status") != READY:
        return decision("LOCAL_PILOT_NOT_READY")
    if set(obj) != FIELDS:
        return decision("UNEXPECTED_OR_MISSING_FIELDS")
    if any(obj[k] is not True for k in TRUE_FIELDS):
        return decision("REQUIRED_EVIDENCE_MISSING")
    if any(obj[k] is not False for k in FALSE_FIELDS):
        return decision("UNSAFE_OR_UNSUPPORTED_CLAIM")
    if obj["evidence_caveat"] != CAVEAT:
        return decision("CAVEAT_MISSING")
    if obj["model_names_reported"] != MODELS:
        return decision("UNAPPROVED_MODEL_PAIR")
    if obj["engine_version_reported"] != "0.10.2":
        return decision("UNREVIEWED_ENGINE_VERSION")
    for field, size in (("report_sha256", 64), ("commit_sha", 40)):
        val = obj[field]
        if (not isinstance(val, str) or re.fullmatch("[0-9a-f]{" + str(size) + "}", val) is None
                or not val.strip("0")):
            return decision("INVALID_DIGEST")
    if obj["test_level"] != "LOCAL_REVIEWED_STATIC_ONLY":
        return decision("UNEXPECTED_PILOT_TEST_LEVEL")
    try:
        if not isinstance(obj["captured_at_utc"], str):
            raise ValueError
        captured = datetime.fromisoformat(obj["captured_at_utc"].replace("Z", "+00:00"))
        if captured.utcoffset() != timedelta(0):
            raise ValueError
        now = now or datetime.now(timezone.utc)
        if captured > now + timedelta(minutes=5) or captured < now - timedelta(hours=72):
            return decision("STALE_OR_FUTURE_RECEIPT")
    except (ValueError, TypeError, OverflowError):
        return decision("INVALID_UTC_TIMESTAMP")
    return decision()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.receipt.is_symlink() or not args.receipt.is_file():
            result = decision("UNSAFE_OR_MISSING_FILE")
        else:
            with args.receipt.open("rb") as f:
                result = validate(f.read(MAX_BYTES + 1))
    except OSError:
        result = decision("RECEIPT_READ_ERROR")
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "HOLD" else 0


if __name__ == "__main__":
    sys.exit(main())
