#!/usr/bin/env python3
"""Persistent source-health state; scoped git CAS, no raw content or public feed writes.

Read a committed state, validate its checksum, then probe. Publish only this
state file, on the latest data branch, if its predecessor is still identical.
Missing/corrupt state fails closed (no silent rate-limit reset).
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import source_health as sh

STATE_PATH = "ops/source-health/state.json"
SCHEMA = "wmm.source_health_state.v1"
LIMIT = 256 * 1024
HEX = re.compile(r"^[a-f0-9]{64}$")
IDS = {p[0]: p[1] for p in sh.PILOT}
STATUSES = {
    "API_SHAPE_MATCH", "ACCESS_RESTRICTED", "NOT_FOUND", "REDIRECT_REVIEW_REQUIRED",
    "RATE_LIMIT_DEFERRED", "TRANSIENT_HTTP", "TRANSIENT_NETWORK", "HTTP_ERROR",
    "INVALID_RESPONSE_OR_POLICY", "TLS_VERIFICATION_FAILED", "CONTENT_TYPE_MISMATCH",
    "SCHEMA_OR_EMPTY_MISMATCH", "BODY_LIMIT", "POLICY_HOLD", "OFFLINE_NOT_CHECKED",
}
ROW_KEYS = {
    "id", "url", "checked_at", "attempts", "http", "status", "last_shape_match_at",
    "last_good_sha256", "last_good_content_changed_at", "semantic_verified",
    "publication_approved", "defer_until", "content_type", "sample_count", "sample_changed",
    "cooldown_origin", "cooldown_observed_at",
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def clock(value):
    if not isinstance(value, str):
        raise ValueError("timestamp missing")
    result = dt.datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("timestamp lacks timezone")
    return result.astimezone(sh.UTC)


def validate_report(report):
    if not isinstance(report, dict) or report.get("schema") != sh.SCHEMA or report.get("publication_approved") is not False:
        raise ValueError("invalid health report")
    if set(report) != {"schema", "generated_at", "inventory", "network_enabled", "approved_pilot_count", "sources", "publication_approved"}:
        raise ValueError("unexpected report fields")
    generated = clock(report["generated_at"])
    if not isinstance(report["inventory"], dict) or report["inventory"].get("places") != 216:
        raise ValueError("invalid inventory")
    if type(report["network_enabled"]) is not bool or type(report["approved_pilot_count"]) is not int or not 0 <= report["approved_pilot_count"] <= len(IDS):
        raise ValueError("invalid policy summary")
    rows = report["sources"]
    if not isinstance(rows, dict) or set(rows) != set(IDS):
        raise ValueError("unexpected source ids")
    for sid, row in rows.items():
        if not isinstance(row, dict) or set(row) - ROW_KEYS or row.get("id") != sid or row.get("url") != IDS[sid]:
            raise ValueError("unexpected source row")
        if row.get("semantic_verified") is not False or row.get("publication_approved") is not False:
            raise ValueError("state cannot authorize publication")
        if row.get("status") not in STATUSES or type(row.get("attempts")) is not int or not 0 <= row["attempts"] <= sh.MAX_ATTEMPTS:
            raise ValueError("invalid source outcome")
        for key in ("checked_at", "last_shape_match_at", "last_good_content_changed_at"):
            if row.get(key) is not None and clock(row[key]) > generated:
                raise ValueError("source timestamp newer than report")
        if row.get("defer_until") is not None:
            clock(row["defer_until"])
        if row.get("last_good_sha256") is not None and not HEX.fullmatch(row["last_good_sha256"]):
            raise ValueError("invalid sample fingerprint")
        if row["status"] == "RATE_LIMIT_DEFERRED" and not row.get("defer_until"):
            raise ValueError("missing defer deadline")
        evidence = [row.get(k) for k in ("last_shape_match_at", "last_good_sha256", "last_good_content_changed_at")]
        if any(evidence) and not all(evidence):
            raise ValueError("incomplete prior success evidence")
        if row.get("last_good_content_changed_at") and clock(row["last_good_content_changed_at"]) > clock(row["last_shape_match_at"]):
            raise ValueError("content changed after last success")
        if "cooldown_origin" in row or "cooldown_observed_at" in row:
            if (row.get("cooldown_origin") != "DAILY_HTTP_ERROR" or row["status"] != "RATE_LIMIT_DEFERRED"
                    or row["attempts"] != 0 or not row.get("cooldown_observed_at")
                    or clock(row["cooldown_observed_at"]) > generated
                    or clock(row["defer_until"]) < clock(row["cooldown_observed_at"]) + dt.timedelta(days=1)):
                raise ValueError("invalid daily cooldown evidence")
        if row["status"] == "API_SHAPE_MATCH":
            if row.get("http") != 200 or not row.get("last_good_sha256") or not row.get("last_shape_match_at") or row["attempts"] < 1:
                raise ValueError("inconsistent shape success")
    return generated


def envelope(report, previous_digest=None):
    validate_report(report)
    if previous_digest is not None and not HEX.fullmatch(previous_digest):
        raise ValueError("invalid predecessor")
    body = {"schema": SCHEMA, "previous_sha256": previous_digest, "report": report}
    return {**body, "sha256": digest(body)}


def validate(state):
    if not isinstance(state, dict) or set(state) != {"schema", "previous_sha256", "report", "sha256"} or state["schema"] != SCHEMA:
        raise ValueError("invalid state envelope")
    expected = envelope(state["report"], state["previous_sha256"])
    if state["sha256"] != expected["sha256"]:
        raise ValueError("state checksum mismatch")
    if len(canonical(state)) > LIMIT:
        raise ValueError("state too large")
    return state


def git(repo, *args, allowed=False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if r.returncode and not allowed:
        raise RuntimeError("git failed: " + args[0])
    return r


def read_committed(repo, ref="HEAD"):
    entry = git(repo, "ls-tree", ref, "--", STATE_PATH).stdout
    if not entry:
        raise ValueError("committed source-health state missing; no automatic bootstrap")
    if not entry.startswith(b"100644 blob "):
        raise ValueError("unexpected state file type")
    raw = git(repo, "show", ref + ":" + STATE_PATH).stdout
    if len(raw) > LIMIT:
        raise ValueError("state too large")
    return validate(json.loads(raw))


def prepare(repo, catalog, registry, output, candidate, now=None, transport=sh.fetch, sleep=sh.time.sleep):
    previous = read_committed(repo)
    now = now or dt.datetime.now(sh.UTC)
    if now <= clock(previous["report"]["generated_at"]):
        raise ValueError("non-monotonic run clock")
    report = sh.run(catalog, registry, previous["report"], now, network=True, transport=transport, sleep=sleep)
    state = envelope(report, previous["sha256"])
    sh.atomic_write(output, report)
    sh.atomic_write(candidate, state)
    return state


def check_transition(current, candidate):
    validate(current)
    validate(candidate)
    if current["sha256"] == candidate["sha256"]:
        return "already"
    if candidate["previous_sha256"] != current["sha256"]:
        raise ValueError("state changed concurrently; rerun from new state")
    if clock(candidate["report"]["generated_at"]) <= clock(current["report"]["generated_at"]):
        raise ValueError("non-monotonic report")
    for sid, old in current["report"]["sources"].items():
        new = candidate["report"]["sources"][sid]
        when = clock(candidate["report"]["generated_at"])
        until = sh.host_defer_until(current["report"]["sources"], old["url"], when)
        if until and candidate["report"]["network_enabled"] and new["status"] != "POLICY_HOLD":
            if new["attempts"] != 0 or not new.get("defer_until") or clock(new["defer_until"]) < clock(until):
                raise ValueError("active host defer window was lost")
        if old.get("defer_until") and clock(old["defer_until"]) > when:
            if new["attempts"] != 0 or not new.get("defer_until") or clock(new["defer_until"]) < clock(old["defer_until"]):
                raise ValueError("active defer window was lost")
        if new["status"] != "API_SHAPE_MATCH":
            for key in ("last_shape_match_at", "last_good_sha256", "last_good_content_changed_at"):
                if new.get(key) != old.get(key):
                    raise ValueError("failure or skip modified prior success evidence")
        for key in ("last_shape_match_at", "last_good_content_changed_at"):
            if old.get(key) and (not new.get(key) or clock(new[key]) < clock(old[key])):
                raise ValueError("prior success evidence regressed")
    return "publish"


def publish(repo, candidate, remote="origin", branch="data"):
    candidate = validate(candidate)
    repo = Path(repo).resolve()
    if git(repo, "branch", "--show-current").stdout.decode().strip() != branch:
        raise ValueError("requires checked-out target branch")
    # Never reset or stage the primary checkout; only a temporary worktree.
    with tempfile.TemporaryDirectory(prefix="wmm-health-") as folder:
        work = Path(folder) / "wt"
        git(repo, "worktree", "add", "--detach", "-q", str(work), "HEAD")
        try:
            for _ in range(3):
                git(repo, "fetch", "-q", remote, f"refs/heads/{branch}:refs/remotes/{remote}/{branch}")
                git(work, "reset", "--hard", f"refs/remotes/{remote}/{branch}")
                current = read_committed(work)
                if check_transition(current, candidate) == "already":
                    return "ALREADY_CURRENT"
                sh.atomic_write(work / STATE_PATH, candidate)
                git(work, "add", "--", STATE_PATH)
                changed = git(work, "diff", "--cached", "--name-only").stdout.decode().splitlines()
                if changed != [STATE_PATH]:
                    raise RuntimeError("unexpected staged paths")
                git(work, "-c", "user.name=WMM source health", "-c", "user.email=wmm-source-health@users.noreply.github.com",
                    "commit", "-m", "Source health state " + candidate["report"]["generated_at"])
                if git(work, "push", remote, "HEAD:refs/heads/" + branch, allowed=True).returncode == 0:
                    return "PERSISTED"
            raise RuntimeError("state publish failed without force push")
        finally:
            git(repo, "worktree", "remove", "--force", str(work))


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(raw)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="action", required=True)
    a = sub.add_parser("prepare")
    a.add_argument("data_branch", type=Path)
    a.add_argument("--output", type=Path, required=True)
    a.add_argument("--candidate", type=Path, required=True)
    b = sub.add_parser("persist")
    b.add_argument("data_branch", type=Path)
    b.add_argument("--candidate", type=Path, required=True)
    args = p.parse_args()
    if args.action == "prepare":
        s = prepare(args.data_branch, load(sh.ROOT / "cf/extra/sources/catalog.json"),
                    load(sh.ROOT / "tools/sources/registry.json"), args.output, args.candidate)
        print("SOURCE_HEALTH_CANDIDATE=" + s["sha256"])
    else:
        print("SOURCE_HEALTH_STATE=" + publish(args.data_branch, load(args.candidate)))


if __name__ == "__main__":
    main()
