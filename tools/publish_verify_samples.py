#!/usr/bin/env python3
"""Persist only SAFE, CURRENT official sample-verification evidence.

Review-only until merged into the authorized src collector. Samples run after
the primary tender publish; never republish stale samples on a newer tender
catalogue. Never publish private upstream lookup URLs, page HTML, tokens, raw
provider payload, contact info, or customer records.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

from publish_site_check import git

UTC = dt.timezone.utc
MAX_SAMPLE_ROWS = 64
MAX_SAMPLE_FILE_BYTES = 750000
MAX_TENDER_AGE = dt.timedelta(hours=2)
OFFICIAL_HOST = {
    "World Bank": "projects.worldbank.org",
    "EU TED": "ted.europa.eu",
    "UK Find a Tender": "www.find-tender.service.gov.uk",
    "UK Contracts Finder": "www.contractsfinder.service.gov.uk",
    "Prozorro (Ukraine)": "prozorro.gov.ua",
}
VERDICTS = {"PASS", "FAIL", "UNKNOWN"}
LINKS = {"ok", "broken", "unknown", "unconfirmed"}
RECORDS = {"match", "mismatch", "unavailable", "cancelled"}


def timestamp(value):
    if not isinstance(value, str) or len(value) > 45:
        raise ValueError("untrusted_tender_timestamp")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("untrusted_tender_timestamp") from exc
    if not parsed.tzinfo:
        raise ValueError("naive_tender_timestamp")
    return parsed.astimezone(UTC)


def sanitized_url(source, value):
    """No query, credentials, fragments, untrusted hosts or nondefault ports."""
    if source not in OFFICIAL_HOST or not isinstance(value, str) or len(value) > 400:
        return ""
    try:
        link = urlsplit(value)
        if (link.scheme != "https" or link.hostname != OFFICIAL_HOST[source]
                or link.port not in (None, 443) or link.username or link.password
                or link.fragment or link.query or not link.path or link.path == "/"):
            return ""
        return value
    except ValueError:
        return ""


def prepare(raw, tender, now=None):
    """Return publication-safe list + dated summary, no external requests."""
    now = now or dt.datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError("now_timezone_missing")
    now = now.astimezone(UTC)
    if not isinstance(raw, list) or len(raw) > MAX_SAMPLE_ROWS:
        raise ValueError("sample_report_invalid_or_unbounded")
    if not isinstance(tender, dict) or type(tender.get("count")) is not int:
        raise ValueError("tender_manifest_invalid")
    published = timestamp(tender.get("updated"))
    lag = now - published
    if not (-dt.timedelta(minutes=5) <= lag <= MAX_TENDER_AGE):
        raise ValueError("sample_report_source_not_current")
    if not isinstance(tender.get("items"), list) or tender["count"] != len(tender["items"]):
        raise ValueError("sample_report_tender_count_mismatch")
    sanitized = []
    for row in raw:
        if not isinstance(row, dict) or row.get("verdict") not in VERDICTS:
            raise ValueError("sample_row_or_verdict_invalid")
        source = row.get("source")
        sid = row.get("sid")
        if not isinstance(source, str) or source not in OFFICIAL_HOST:
            raise ValueError("unapproved_sample_source")
        if not isinstance(sid, str) or not re.fullmatch(r"[0-9A-Za-z_.:-]{1,100}", sid):
            raise ValueError("untrusted_notice_id")
        url = sanitized_url(source, row.get("url"))
        link = row.get("link") if row.get("link") in LINKS else "unknown"
        record = row.get("record") if row.get("record") in RECORDS else "unavailable"
        orig_verdict = row["verdict"]
        # A source-original notice URL that is not demonstrably safe cannot
        # appear as a verified PASS in the public report.
        public_verdict = ("FAIL" if orig_verdict == "FAIL" else
                          "PASS" if orig_verdict == "PASS" and url
                          and link == "ok" and record == "match" else "UNKNOWN")
        code = row.get("url_status")
        if type(code) is not int or not (100 <= code <= 599):
            code = None
        deadline = row.get("site_deadline")
        if not isinstance(deadline, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
            deadline = ""
        sanitized.append({
            "source": source, "sid": sid, "url": url,
            "url_redacted": not bool(url), "url_status": code,
            "site_deadline": deadline,
            "link": link, "record": record, "verdict": public_verdict,
        })
    counts = {k: sum(x["verdict"] == k for x in sanitized) for k in ("PASS", "FAIL", "UNKNOWN")}
    good = bool(sanitized) and not counts["FAIL"] and counts["PASS"] * 2 >= len(sanitized)
    meta = {
        "schema": 1,
        "checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tenders_updated": published.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sample_count": len(sanitized),
        "counts": counts,
        "status": "PASS" if good else "FAIL",
        "scope": "SAMPLED_NOT_ALL_TENDERS",
        "official_source_query_details_excluded": True,
        "live_bid_submission_verified": False,
    }
    return sanitized, meta


def validate_sample_proof(proof, raw_bytes, tender, now, expected_run_id=None):
    """Only this runner's post-tender sample output can become public evidence.

    mtime and Git checkout time are not provenance: an old checked-out sample
    may look new. Bind exact file bytes to a source catalogue UTC timestamp and
    GitHub's real workflow run ID. No proof => no publication, even on failure.
    """
    if not isinstance(proof, dict) or type(proof.get("schema")) is not int or proof["schema"] != 1:
        raise ValueError("verification_proof_missing_or_invalid")
    if not isinstance(raw_bytes, bytes):
        raise ValueError("verification_proof_bytes_missing")
    if hashlib.sha256(raw_bytes).hexdigest() != proof.get("sha256"):
        raise ValueError("verification_proof_sha256_mismatch")
    clock = timestamp(proof.get("generated_at"))
    tender_clock = timestamp(tender.get("updated"))
    now = now.astimezone(UTC)
    age = now - clock
    if not (-dt.timedelta(minutes=5) <= age <= MAX_TENDER_AGE):
        raise ValueError("verification_proof_stale_or_future")
    if not (-dt.timedelta(minutes=5) <= clock - tender_clock <= MAX_TENDER_AGE):
        raise ValueError("verification_proof_source_not_current")
    if proof.get("tenders_updated") != tender.get("updated"):
        raise ValueError("verification_proof_catalogue_mismatch")
    run_id = proof.get("run_id")
    if not isinstance(run_id, str) or not run_id:
        raise ValueError("verification_proof_run_missing")
    if expected_run_id is not None and run_id != expected_run_id:
        raise ValueError("verification_proof_wrong_runner")
    return clock


def should_publish(existing, candidate):
    if not isinstance(existing, dict):
        return True
    try:
        return timestamp(existing.get("checked_at")) < timestamp(candidate["checked_at"])
    except (TypeError, ValueError, KeyError):
        return True


def publish(data_branch, *, now=None):
    data_branch = Path(data_branch).resolve()
    if git(data_branch, "branch", "--show-current").stdout.strip() != "data":
        raise ValueError("requires_checked_out_data_branch")
    local_tender = json.loads((data_branch / "feeds" / "tenders.json").read_text(encoding="utf8"))
    raw_path = data_branch / "feeds" / "verify_samples.json"
    if raw_path.stat().st_size > MAX_SAMPLE_FILE_BYTES:
        raise ValueError("raw_samples_too_large")
    raw_bytes = raw_path.read_bytes()
    raw = json.loads(raw_bytes)
    proof_path = data_branch.parent / "review-evidence" / "sample_verification_proof.json"
    proof = json.loads(proof_path.read_text(encoding="utf8"))
    real_now = now or dt.datetime.now(UTC)
    generated = validate_sample_proof(
        proof, raw_bytes, local_tender, real_now,
        expected_run_id=os.environ.get("GITHUB_RUN_ID") or None)
    safe_rows, meta = prepare(raw, local_tender, real_now)
    # checked_at is actual sample read completion, not the later retry shell.
    meta["checked_at"] = generated.strftime("%Y-%m-%dT%H:%M:%SZ")
    # Proof is preserved even if a sampled external URL was unavailable/FAIL.
    payload = json.dumps(safe_rows, ensure_ascii=False, indent=1) + "\n"
    meta_text = json.dumps(meta, ensure_ascii=False, indent=2) + "\n"
    safe_artifact = data_branch.parent / "review-evidence" / "verified_samples_safe.json"
    safe_artifact.parent.mkdir(exist_ok=True)
    safe_artifact.write_text(payload, encoding="utf8")

    # Do NOT leave raw verification traces in the artifact collected later.
    raw_path.write_text(payload, encoding="utf8")
    # Keep the original verification timestamp and runner identity, but let
    # a retried publisher verify the now-sanitized local file by content hash.
    proof["sha256"] = hashlib.sha256(payload.encode("utf8")).hexdigest()
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=1)+"\n",
                          encoding="utf8")
    with tempfile.TemporaryDirectory(prefix="wmm-verified-sample-") as base:
        worktree = Path(base) / "wt"
        git(data_branch, "worktree", "add", "--detach", "-q", str(worktree), "HEAD")
        try:
            for attempt in range(1, 4):
                if attempt > 1:
                    git(data_branch, "fetch", "-q", "origin", "data:refs/remotes/origin/data")
                    git(worktree, "reset", "--hard", "origin/data")
                remote = json.loads((worktree / "feeds" / "tenders.json").read_text(encoding="utf8"))
                # Never attach yesterday's sampled outcomes to today's catalogue.
                if timestamp(remote.get("updated")) != timestamp(meta["tenders_updated"]):
                    raise ValueError("source_catalogue_changed_before_sample_persist")
                meta_dest = worktree / "feeds" / "verify_samples_meta.json"
                try:
                    previous = json.loads(meta_dest.read_text(encoding="utf8"))
                except (OSError, ValueError):
                    previous = None
                if not should_publish(previous, meta):
                    print("VERIFY_SAMPLES_ALREADY_CURRENT_OR_NEWER=YES")
                    return meta
                (worktree / "feeds" / "verify_samples.json").write_text(payload, encoding="utf8")
                meta_dest.write_text(meta_text, encoding="utf8")
                git(worktree, "add", "--", "feeds/verify_samples.json",
                    "feeds/verify_samples_meta.json")
                if git(worktree, "diff", "--cached", "--quiet", allow_fail=True).returncode == 0:
                    print("VERIFY_SAMPLES_NO_CHANGE=YES")
                    return meta
                git(worktree, "config", "user.name", "GOV RADAR bot")
                git(worktree, "config", "user.email", "lede.governance@example.invalid")
                git(worktree, "commit", "-m", "Sample verification " + meta["checked_at"])
                pushed = git(worktree, "push", "origin", "HEAD:refs/heads/data", allow_fail=True)
                if pushed.returncode == 0:
                    print("VERIFY_SAMPLES_EVIDENCE_PUBLISHED=YES")
                    print("VERIFY_SAMPLES_PUBLIC_VERDICT=" + meta["status"])
                    return meta
            raise RuntimeError("VERIFY_SAMPLES_PUBLISH_FAILED_no_forced_push")
        finally:
            git(data_branch, "worktree", "remove", "--force", str(worktree))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data_branch")
    args = p.parse_args()
    publish(args.data_branch)


if __name__ == "__main__":
    main()
