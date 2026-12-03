#!/usr/bin/env python3
"""Unprivileged GitHub issue intake receipt. No queue, commands, push or deploy."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

REPO = "leedukyoung74-wq/govradar-site"
SCHEMA = "WMM_TURNKEY_INTAKE_RECEIPT_V03"
ISSUE_ACTIONS = {"opened", "edited", "reopened", "closed"}
COMMENT_ACTIONS = {"created", "edited"}
FORBIDDEN_ACTIONS = [
    "execute_local_command", "run_model", "write_source", "claim_native_queue",
    "merge", "git_push", "production_deploy", "paid_api", "external_message",
    "credentials_change", "payment_change",
]


class IntakeError(ValueError):
    """A webhook payload cannot be trusted as an executable instruction."""


def _sha(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _text(value, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise IntakeError("INVALID_" + field)
    if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in value):
        raise IntakeError("INVALID_CONTROL_CHARACTER_" + field)
    return value.strip()


def receipt_from_github(event: dict, *, trusted_comment_author: str | None = None) -> dict:
    """Return non-executable, deterministic receipt for a genuine GitHub-shaped event.

    Webhook structure is not authentication. The GitHub connector/Actions must
    authenticate the event; the receipt never grants write/execute permissions.
    """
    if not isinstance(event, dict):
        raise IntakeError("INVALID_EVENT")
    repository = event.get("repository")
    if not isinstance(repository, dict) or repository.get("full_name") != REPO:
        raise IntakeError("UNTRUSTED_REPOSITORY")
    if type(repository.get("private")) is not bool:
        raise IntakeError("MISSING_REPOSITORY_VISIBILITY")
    issue = event.get("issue")
    if not isinstance(issue, dict):
        raise IntakeError("MISSING_ISSUE")
    num = issue.get("number")
    if type(num) is not int or not 0 < num <= 2147483647:
        raise IntakeError("INVALID_ISSUE_NUMBER")
    url = f"https://github.com/{REPO}/issues/{num}"
    if issue.get("html_url") != url:
        raise IntakeError("SOURCE_URL_SPOOF")
    title = _text(issue.get("title"), "TITLE", 300)
    state = issue.get("state")
    if state not in ("open", "closed"):
        raise IntakeError("INVALID_ISSUE_STATE")
    body = issue.get("body")
    if body is None:
        body = ""
    if not isinstance(body, str) or len(body) > 200000:
        raise IntakeError("INVALID_BODY")
    action = _text(event.get("action"), "ACTION", 40)
    labels = issue.get("labels", [])
    if not isinstance(labels, list) or len(labels) > 100:
        raise IntakeError("INVALID_LABELS")

    if "comment" in event:
        if action not in COMMENT_ACTIONS:
            raise IntakeError("UNSUPPORTED_COMMENT_ACTION")
        comment = event["comment"]
        if not isinstance(comment, dict) or type(comment.get("id")) is not int or comment["id"] <= 0:
            raise IntakeError("INVALID_COMMENT")
        author = comment.get("user", {}).get("login") if isinstance(comment.get("user"), dict) else None
        if not isinstance(author, str) or not author:
            raise IntakeError("INVALID_COMMENT_AUTHOR")
        comment_body = comment.get("body", "")
        if not isinstance(comment_body, str) or len(comment_body) > 100000:
            raise IntakeError("INVALID_COMMENT_BODY")
        event_id = f"issue-{num}-comment-{comment['id']}"
        author_verified = bool(trusted_comment_author and author == trusted_comment_author)
        fingerprint = _sha(json.dumps([title, body, comment_body, action, state, author, author_verified], ensure_ascii=True))
        status = (
            "IGNORE_CLOSED_ISSUE" if state == "closed" else
            "HOLD_NATIVE_QUEUE_NOT_ATTACHED" if author_verified else
            "HOLD_UNTRUSTED_COMMENT_AUTHOR"
        )
        source = "GITHUB_ISSUE_COMMENT"
    else:
        if action not in ISSUE_ACTIONS:
            raise IntakeError("UNSUPPORTED_ISSUE_ACTION")
        event_id = f"issue-{num}"
        author_verified = False
        fingerprint = _sha(json.dumps([title, body, state, action], ensure_ascii=True))
        status = "IGNORE_CLOSED_ISSUE" if state == "closed" else "HOLD_NATIVE_QUEUE_NOT_ATTACHED"
        source = "GITHUB_ISSUE"

    names = set()
    for lab in labels:
        v = lab.get("name") if isinstance(lab, dict) else lab
        if isinstance(v, str):
            names.add(v.strip().upper())
    priority = next(
        (p for p in ("P0", "P1", "P2", "P3")
         if f"[{p}]" in title[:80].upper() or p in names or f"PRIORITY:{p}" in names),
        "P2",
    )
    return {
        "schema": SCHEMA,
        "work_id": f"WMM-GH-{num}",
        "event_id": event_id,
        "revision_sha256": _sha(json.dumps([REPO, event_id, fingerprint, priority], ensure_ascii=True)),
        "body_sha256": _sha(body),
        "source": source,
        "source_url": url,
        "source_action": action,
        "source_state": state,
        "project": "WMM_CONTROL",
        "priority": priority,
        "title": title,
        "status": status,
        "native_runtime_verified": False,
        "native_queue_attached": False,
        "execution_requested": False,
        "local_model_called": False,
        "code_commits": 0,
        "allowed_paths": [],
        "acceptance_tests": [],
        "forbidden_actions": FORBIDDEN_ACTIONS[:],
        "comment_author_verified": author_verified,
        "production_deployed": False,
        "paid_api_enabled": False,
        "note": "Evidence receipt only. Native TURNKEY contract is not yet connected.",
    }


def dedupe_receipts(receipts: list[dict]) -> list[dict]:
    """Collapse repeated revisions; reject same revision with different content."""
    known = {}
    for receipt in receipts:
        if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA:
            raise IntakeError("BAD_RECEIPT_SCHEMA")
        if receipt.get("priority") not in ("P0", "P1", "P2", "P3"):
            raise IntakeError("BAD_RECEIPT_PRIORITY")
        if not isinstance(receipt.get("work_id"), str) or not re.fullmatch(r"WMM-GH-[1-9][0-9]*", receipt["work_id"]):
            raise IntakeError("BAD_RECEIPT_WORK_ID")
        digest = receipt.get("revision_sha256")
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise IntakeError("BAD_RECEIPT_DIGEST")
        if digest in known and receipt != known[digest]:
            raise IntakeError("CONFLICTING_RECEIPT_REVISION")
        known[digest] = receipt
    return sorted(known.values(), key=lambda r: (int(r["priority"][1:]), r["work_id"], r["revision_sha256"]))


def evidence_status(evidence: dict) -> str:
    """Do not mistake untrusted status flags for verified running automation."""
    if not isinstance(evidence, dict):
        raise IntakeError("BAD_EVIDENCE")
    if evidence.get("native_runtime_verified") is not True or evidence.get("native_queue_attached") is not True:
        return "HOLD_NATIVE_QUEUE_NOT_ATTACHED"
    if evidence.get("coder_model_called") is not True or evidence.get("reviewer_model_called") is not True:
        return "HOLD_REAL_MODEL_E2E_UNVERIFIED"
    files = evidence.get("changed_files")
    sha = evidence.get("commit_sha")
    if (not isinstance(files, list) or not files or
            any(not isinstance(f, str) or not f.strip() for f in files) or
            not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha)):
        return "HOLD_NO_CODE_CHANGE"
    if evidence.get("independent_review_approved") is not True:
        return "HOLD_REVIEW_NOT_APPROVED"
    if evidence.get("focused_tests_pass") is not True:
        return "HOLD_FOCUSED_TESTS_NOT_PASS"
    if evidence.get("production_deployed"):
        return "HOLD_PRODUCTION_DEPLOYMENT_REQUIRES_APPROVAL"
    if evidence.get("full_ci_pass") is not True:
        return "LOCAL_CODE_FOCUSED_PASS_CI_PENDING"
    # No trusted external CI readback here: booleans are not evidence.
    return "HOLD_CI_RESULT_NEEDS_TRUSTED_READBACK"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Stateless GitHub evidence intake, NO EXECUTION")
    p.add_argument("--event", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--trusted-comment-author", default=None)
    a = p.parse_args(argv)
    try:
        if a.event.stat().st_size > 250000:
            raise IntakeError("EVENT_TOO_LARGE")
        event = json.loads(a.event.read_text(encoding="utf-8"))
        receipt = receipt_from_github(event, trusted_comment_author=a.trusted_comment_author)
        a.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile("w", dir=a.output.parent, prefix=".wmm-receipt-",
                                             suffix=".tmp", encoding="utf-8", delete=False) as f:
                temporary = f.name
                json.dump(receipt, f, ensure_ascii=False, indent=2, sort_keys=True)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, a.output)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
        print(f"RECEIPT_ONLY {receipt['work_id']} {receipt['status']}")
        return 0
    except (IntakeError, OSError, ValueError) as e:
        print("INTAKE_REJECTED " + type(e).__name__ + ": " + str(e)[:150])
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
