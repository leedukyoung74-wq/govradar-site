#!/usr/bin/env python3
"""WMM GOV RADAR daily feed freshness gate. No source API calls or publication.

Used by two existing, trusted workflows:
- DEFAULT branch daily schedule: skip a delayed duplicate if today's KST feed
  was already published by a successful fallback.
- EXISTING hourly watch's workflow_run: recover when that day's scheduled
  feed has not published after 00:05 KST, with a conservative 3h cooldown
  and at most two fallback attempts per KST day.

Read only two public GitHub Actions metadata lists when mode=fallback.
Never print GitHub tokens, provider raw HTTP responses, customer records.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

UTC = dt.timezone.utc
KST = dt.timezone(dt.timedelta(hours=9))
REPO = "leedukyoung74-wq/govradar-site"
WORKFLOWS = ("schedule.yml", "wmm_daily_gap_recovery.yml")
RETRY_COOLDOWN = dt.timedelta(hours=3)
FALLBACK_START = dt.time(0, 5)  # 2026-12-25 owner request: the new KST day starts collecting right after midnight
PM_SLOT_START = dt.time(17, 0)  # 13:37 KST AM publish must not suppress 18:23 PM collection
PM_FALLBACK_START = dt.time(18, 30)  # Let the 17:10 timer finish; never race it at 17:01.
MAX_FALLBACKS_PER_KST_DAY = 2


def read_utc(value):
    if not isinstance(value, str) or len(value) > 45:
        return None
    try:
        moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return moment.astimezone(UTC) if moment.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def read_feed_times(folder):
    root = Path(folder)
    result = {}
    for name in ("tenders.json", "today.json"):
        try:
            item = json.loads((root / "feeds" / name).read_text(encoding="utf-8"))
            value = item.get("updated") if isinstance(item, dict) else None
        except (OSError, UnicodeError, TypeError, ValueError):
            value = None
        result[name] = read_utc(value)
    return result


# Many unrelated issue comments create skipped GitHub run records. A single
# page of 30 can hide actual recovery attempts, defeating the 2/day cap.
# Bound pagination and FAIL CLOSED if the current KST workday cannot be proved.
RUNS_PER_PAGE = 50
MAX_RUN_PAGES = 5

def get_runs(name, token, *, now=None):
    if name not in WORKFLOWS:
        raise ValueError("workflow name not allowlisted")
    if not token:
        raise ValueError("metadata token missing")
    now = now or dt.datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError("metadata clock timezone missing")
    kst_today = now.astimezone(KST).date()
    boundary = dt.datetime.combine(kst_today, FALLBACK_START, tzinfo=KST).astimezone(UTC)
    collected = []
    for page in range(1, MAX_RUN_PAGES + 1):
        url = ("https://api.github.com/repos/" + REPO +
               "/actions/workflows/" + name +
               "/runs?per_page=" + str(RUNS_PER_PAGE) + "&page=" + str(page))
        request = urllib.request.Request(
            url, method="GET",
            headers={"Authorization": "Bearer " + token,
                     "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28",
                     "User-Agent": "WMM-daily-gap-readonly/1.0"})
        with urllib.request.urlopen(request, timeout=12) as response:
            if response.status != 200:
                raise ValueError("GitHub metadata status")
            raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ValueError("GitHub metadata response too large")
        parsed = json.loads(raw)
        runs = parsed.get("workflow_runs") if isinstance(parsed, dict) else None
        if not isinstance(runs, list) or len(runs) > RUNS_PER_PAGE:
            raise ValueError("invalid metadata schema")
        dates = []
        for run in runs:
            if not isinstance(run, dict):
                raise ValueError("invalid run metadata")
            when = read_utc(run.get("created_at"))
            if when is None or when > now + dt.timedelta(minutes=5):
                raise ValueError("invalid run clock")
            dates.append(when)
        # The GH Actions runs API returns newest records first. If that
        # ordering changes, do not claim a complete cooldown history.
        if collected:
            previous = read_utc(collected[-1].get("created_at"))
            if dates and previous < dates[0]:
                raise ValueError("non_monotonic_run_pages")
        collected.extend(runs)
        if len(runs) < RUNS_PER_PAGE or any(x < boundary for x in dates):
            return collected
    # Safety > liveness: never forget the 2/day cap just because skipped
    # issue-comment noise has pushed actual attempts beyond five pages.
    raise ValueError("recent_run_history_saturated")


# Use server-side GitHub conclusion/status filters. Unrelated issue comments
# cause many all-SKIPPED workflow shells, sometimes hundreds in a few seconds.
# An unfiltered five-page history then saturates before we can see real jobs.
# GitHub REST supports status=success|failure|... and omitting skipped. Include
# active and unusual statuses: never silently ignore a potentially busy run.
REAL_RECOVERY_STATUSES = (
    "success", "failure", "cancelled", "timed_out", "in_progress", "queued",
    "waiting", "pending", "requested", "action_required", "neutral", "stale",
)

def get_non_skipped_recovery_runs(token, *, now=None):
    """Bounded recovery history without unrelated skipped issue-comment shells.

    No data writes. Each supported server-side status requires at least one GET;
    if any response is incomplete, improperly filtered or saturated, block
    rather than silently forgetting cooldown/cap. This is the existing GitHub
    API, not a new vendor API or scheduled job.
    """
    if not token:
        raise ValueError("metadata token missing")
    now = now or dt.datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError("metadata clock timezone missing")
    today = now.astimezone(KST).date()
    boundary = dt.datetime.combine(today, FALLBACK_START, tzinfo=KST).astimezone(UTC)
    by_id = {}
    for status in REAL_RECOVERY_STATUSES:
        previous = None
        complete = False
        for page in range(1, MAX_RUN_PAGES + 1):
            url = ("https://api.github.com/repos/" + REPO
                   + "/actions/workflows/wmm_daily_gap_recovery.yml/"
                   + "runs?status=" + status + "&per_page=" +
                   str(RUNS_PER_PAGE) + "&page=" + str(page))
            request = urllib.request.Request(
                url, method="GET",
                headers={"Authorization": "Bearer " + token,
                         "Accept": "application/vnd.github+json",
                         "X-GitHub-Api-Version": "2022-11-28",
                         "User-Agent": "WMM-daily-recovery-filtered-readonly/1.0"})
            with urllib.request.urlopen(request, timeout=12) as response:
                if response.status != 200:
                    raise ValueError("GitHub filtered metadata HTTP status")
                raw = response.read(1_000_001)
                if len(raw) > 1_000_000:
                    raise ValueError("GitHub filtered metadata too large")
            parsed = json.loads(raw)
            runs = parsed.get("workflow_runs") if isinstance(parsed, dict) else None
            if not isinstance(runs, list) or len(runs) > RUNS_PER_PAGE:
                raise ValueError("invalid filtered recovery schema")
            dates = []
            for run in runs:
                if not isinstance(run, dict) or type(run.get("id")) is not int:
                    raise ValueError("invalid filtered recovery run")
                when = read_utc(run.get("created_at"))
                if when is None or when > now + dt.timedelta(minutes=5):
                    raise ValueError("invalid filtered recovery timestamp")
                # A filter-ignoring API response is NOT reliable evidence.
                if run.get("conclusion") == "skipped":
                    raise ValueError("filtered_recovery_returned_skipped_shell")
                if (status in ("in_progress", "queued", "waiting", "pending",
                              "requested") and run.get("status") != status):
                    raise ValueError("filtered_recovery_status_mismatch")
                if (status not in ("in_progress", "queued", "waiting",
                                    "pending", "requested") and
                        run.get("conclusion") != status):
                    raise ValueError("filtered_recovery_conclusion_mismatch")
                dates.append(when)
                if previous is not None and when > previous:
                    raise ValueError("non_monotonic_filtered_recovery_history")
                previous = when
                if when < boundary:
                    continue
                old = by_id.get(run["id"])
                if old is not None and (old.get("status") != run.get("status")
                                        or old.get("conclusion") != run.get("conclusion")):
                    raise ValueError("recovery_run_changed_during_readback")
                by_id[run["id"]] = run
            if len(runs) < RUNS_PER_PAGE or any(d < boundary for d in dates):
                complete = True
                break
        if not complete:
            raise ValueError("recent_run_history_saturated")
    return sorted(by_id.values(), key=lambda r: r["created_at"], reverse=True)


MAX_FALLBACK_JOB_LOOKUPS = 12  # Bounded GitHub API budget; no webhook dispatch.

def read_fallback_jobs(run_id, token):
    """Read only bounded GH job metadata. No reruns or workflow dispatch."""
    if type(run_id) is not int or run_id <= 0 or not token:
        raise ValueError("fallback_run_identity_missing")
    url = ("https://api.github.com/repos/" + REPO + "/actions/runs/" +
           str(run_id) + "/jobs?per_page=50")
    request = urllib.request.Request(
        url, method="GET",
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "WMM-daily-fallback-jobs-readonly/1.0"})
    with urllib.request.urlopen(request, timeout=12) as response:
        if response.status != 200:
            raise ValueError("fallback_jobs_http_error")
        raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("fallback_jobs_response_too_large")
    parsed = json.loads(raw)
    if (not isinstance(parsed, dict) or
        type(parsed.get("total_count")) is not int or
        not (1 <= parsed["total_count"] <= 50) or
        not isinstance(parsed.get("jobs"), list) or
        len(parsed["jobs"]) != parsed["total_count"] or
        any(not isinstance(j, dict) for j in parsed["jobs"])):
        raise ValueError("fallback_jobs_incomplete")
    return parsed["jobs"]


def classify_actual_fallback_attempts(runs, token, now, current_id=None,
                                     job_reader=read_fallback_jobs):
    """Only an attempted refresh consumes the daily fallback attempt budget.

    GitHub can mark workflows SUCCESS when a no-op due check succeeds.
    A completed run with refresh SKIPPED did not attempt ingestion and must
    not exhaust the two genuine recovery attempts. An active run remains
    conservatively counted; ambiguous completed metadata blocks the action.
    """
    if now.tzinfo is None:
        raise ValueError("metadata_clock_naive")
    today = now.astimezone(KST).date()
    start = dt.datetime.combine(today, FALLBACK_START, tzinfo=KST).astimezone(UTC)
    verified, checks = [], 0
    for item in runs:
        if not isinstance(item, dict):
            raise ValueError("fallback_run_not_object")
        if item.get("event") not in ("workflow_run", "issue_comment", "workflow_dispatch", "schedule"):
            continue
        if str(item.get("id")) == str(current_id):
            continue
        when = read_utc(item.get("created_at"))
        if when is None or when > now + dt.timedelta(minutes=5):
            raise ValueError("fallback_run_timestamp_invalid")
        if not (start <= when <= now):
            continue
        if item.get("conclusion") == "skipped":
            continue
        copy = dict(item)
        if item.get("status") != "completed":
            if item.get("status") not in (
                    "queued", "pending", "in_progress", "waiting", "requested"):
                raise ValueError("fallback_run_status_unverified")
            verified.append(copy)
            continue
        if item.get("conclusion") not in (
                "success", "failure", "cancelled", "timed_out"):
            raise ValueError("fallback_run_conclusion_unverified")
        checks += 1
        if checks > MAX_FALLBACK_JOB_LOOKUPS:
            raise ValueError("fallback_job_lookup_budget_exceeded")
        jobs = job_reader(item.get("id"), token)
        matches = [j for j in jobs if str(j.get("name") or "").split(" /", 1)[0] == "refresh"]
        if not matches:
            raise ValueError("fallback_refresh_job_missing")
        if any(j.get("status") != "completed" or j.get("conclusion") not in (
               "success", "failure", "cancelled", "timed_out", "skipped")
               for j in matches):
            raise ValueError("fallback_refresh_job_unverified")
        if all(j["conclusion"] == "skipped" for j in matches):
            continue
        verified.append(copy)
    return verified


def decision(stamps, now, mode="fallback", scheduled=None, fallback=None,
             current_id=None, scheduled_slot="am"):
    if now.tzinfo is None:
        raise ValueError("timezone-aware now required")
    now = now.astimezone(KST)
    today = now.date()
    if any(stamps.get(n) is None for n in ("tenders.json", "today.json")):
        return "BLOCKED_MISSING_PUBLICATION_TIMESTAMP", False
    dates = [stamps[n].astimezone(KST) for n in ("tenders.json", "today.json")]
    if any(x > now + dt.timedelta(minutes=5) for x in dates):
        return "BLOCKED_PUBLICATION_CLOCK_SKEW", False
    # GitHub schedule may run hours late: do not classify an AM event that
    # actually runs after 17:00 KST as "morning already published" and silently
    # discard the owner's second daily feed. The published PM feed remains the
    # independent dedup gate. Manual/fallback behavior is unchanged.
    if mode == "scheduled" and scheduled_slot == "auto":
        scheduled_slot = "pm" if now.time() >= PM_SLOT_START else "am"
    if mode == "scheduled" and scheduled_slot == "pm":
        if now.time() < PM_SLOT_START:
            return "DEFER_PM_UNTIL_1700_KST", False
        if all(x.date() == today and x.time() >= PM_SLOT_START for x in dates):
            return "PM_ALREADY_PUBLISHED", False
        return "SCHEDULED_PM_REFRESH_DUE", True
    all_today = all(x.date() == today for x in dates)
    # The owner requires TWO daily feed windows. A successful morning write
    # must not hide a missing PM publication when the 17:10 timer is dropped.
    # Delay any backup until 18:30 to avoid racing a legitimate late timer.
    pm_missing = (mode == "fallback" and all_today and
                  any(x.time() < PM_SLOT_START for x in dates) and
                  now.time() >= PM_SLOT_START)
    if all_today and not pm_missing:
        return "TODAY_ALREADY_PUBLISHED", False
    if any(x.date() > today for x in dates):
        return "BLOCKED_PUBLICATION_CLOCK_SKEW", False
    if mode == "scheduled":
        return "SCHEDULED_DAILY_MISSING_FOR_TODAY", True
    if mode != "fallback":
        raise ValueError("unapproved mode")
    if now.time() < FALLBACK_START:
        return "DEFER_UNTIL_0005_KST", False
    if pm_missing and now.time() < PM_FALLBACK_START:
        return "DEFER_PM_FALLBACK_UNTIL_1830_KST", False
    if scheduled is None or fallback is None:
        return "BLOCKED_GITHUB_METADATA_MISSING", False

    # Even a started official daily schedule may still be running or publishing.
    # Never race a recently started scheduled daily job.
    for run in scheduled:
        if not isinstance(run, dict) or run.get("event") != "schedule":
            continue
        started = read_utc(run.get("created_at"))
        if started is None:
            continue
        elapsed = now - started.astimezone(KST)
        # Never race a scheduled job that is still active, even if GitHub
        # held it in queue beyond the three-hour completed-run cooldown.
        # A start timestamp up to five minutes in the future is clock
        # uncertainty, not permission to launch another collector.
        if started.astimezone(KST).date() == today and (
                run.get("status") != "completed" or
                -dt.timedelta(minutes=5) <= elapsed < dt.timedelta(0)):
            return "RECENT_PRIMARY_DAILY_ATTEMPT", False
        if dt.timedelta(0) <= elapsed < RETRY_COOLDOWN:
            # GitHub records a "success" when preflight succeeds even if its
            # daily child was SKIPPED. That shell cannot hold up a missed PM
            # recovery for three hours when NEITHER mandatory manifest proves
            # a publication from this primary run. Protect in-flight runs
            # and allow a 20-min CDN/runner-grace after completion; unknown
            # metadata remains blocked rather than guessing success.
            con = run.get("conclusion")
            ended = run.get("status") == "completed" and con in (
                "success", "failure", "cancelled", "timed_out")
            waited = elapsed >= dt.timedelta(minutes=20)
            both_published_since_primary = all(
                stamps[k] >= started - dt.timedelta(minutes=2)
                for k in ("tenders.json", "today.json"))
            if ended and waited and not both_published_since_primary:
                continue  # no complete publication: safe to apply later cooldown/cap
            return "RECENT_PRIMARY_DAILY_ATTEMPT", False

    recent_fallback = []
    day_start = dt.datetime.combine(today, FALLBACK_START, tzinfo=KST)
    for run in fallback:
        if not isinstance(run, dict) or run.get("event") not in (
                "workflow_run", "issue_comment", "workflow_dispatch", "schedule"):
            continue
        if str(run.get("id")) == str(current_id):
            continue
        # The API returns skipped issue_comment workflows for EVERY unrelated
        # owner note, including our audit handoff comments. Such a run never
        # entered the guarded 'due' job and must not consume one of the two
        # daily fallback attempts or delay a needed actual recovery.
        if run.get("conclusion") == "skipped":
            continue
        started = read_utc(run.get("created_at"))
        if started is None:
            continue
        started = started.astimezone(KST)
        if day_start <= started <= now:
            recent_fallback.append(started)
    if len(recent_fallback) >= MAX_FALLBACKS_PER_KST_DAY:
        return "DAILY_FALLBACK_ATTEMPT_CAP", False
    if recent_fallback and now - max(recent_fallback) < RETRY_COOLDOWN:
        return "DAILY_FALLBACK_COOLDOWN", False
    return ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT" if pm_missing
            else "MISSING_TODAY_AND_SAFE_TO_COLLECT"), True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("scheduled", "fallback"), required=True)
    p.add_argument("--slot", choices=("am", "pm", "auto"), default="am", help="Scheduled window; auto uses actual KST time, fallback stays once/day")
    p.add_argument("--data", type=Path, required=True)
    a = p.parse_args()
    now = dt.datetime.now(UTC)
    stamps = read_feed_times(a.data)
    if a.mode == "scheduled":
        reason, due = decision(stamps, now, "scheduled", scheduled_slot=a.slot)
    else:
        # Local read-only preflight must use the fallback policy, including its
        # PM slot. Applying scheduled AM dedup here was suppressing ALL PM backups.
        # Empty metadata is only an eligibility check; actual publication still
        # requires current GitHub run/cooldown metadata before we set due=true.
        preliminary, eligible = decision(
            stamps, now, "fallback", [], [], os.environ.get("GITHUB_RUN_ID"))
        if not eligible:
            reason, due = preliminary, False
        else:
            try:
                token = os.environ.get("GH_TOKEN", "")
                scheduled = get_runs("schedule.yml", token, now=now)
                fallback = get_non_skipped_recovery_runs(token, now=now)
                fallback = classify_actual_fallback_attempts(
                    fallback, token, now, os.environ.get("GITHUB_RUN_ID"))
                reason, due = decision(
                    stamps, now, "fallback", scheduled, fallback,
                    os.environ.get("GITHUB_RUN_ID"))
            except ValueError as exc:
                reason = ("BLOCKED_GITHUB_HISTORY_SATURATED"
                          if str(exc) == "recent_run_history_saturated"
                          else "BLOCKED_GITHUB_METADATA_ERROR")
                due = False
            except (OSError, TypeError, urllib.error.URLError, json.JSONDecodeError):
                reason, due = "BLOCKED_GITHUB_METADATA_ERROR", False

    result = {"gate": "WMM_DAILY_MISSING_ONLY", "mode": a.mode,
              "status": reason, "due": due, "checked_at_utc": now.isoformat(),
              "source_requests": 0, "items_published_by_gate": 0,
              "secret_exposed": False, "data_files_modified": False}
    print(json.dumps(result, sort_keys=True))
    if os.environ.get("GITHUB_OUTPUT"):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write("due=" + str(due).lower() + "\n")
            out.write("reason=" + reason + "\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            out.write("\n### Daily feed due-check: " + reason +
                      "\n\nNo public data modified by this gate. "
                      "Publish and official-source validation occur only in the "
                      "existing reusable collector after this gate passes.\n")
    # A protective BLOCKED result is a real operational failure, not a
    # successful collection. Surface it as a red workflow job to the owner.
    if reason.startswith("BLOCKED_"):
        print("::error title=WMM feed due-check blocked::" + reason)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
