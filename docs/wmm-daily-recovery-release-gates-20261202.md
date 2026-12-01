# WMM GOV RADAR — Daily AM/PM rescue: P0 release gates (2026-12-02 KST)

**Status: PR review and release checklist. After any merge, verify real scheduled jobs and published data before claiming 24/7 operation.** This document does not authorize paid APIs, customer actions or changes to billing. PR: https://github.com/leedukyoung74-wq/govradar-site/pull/430

## 1. What was observed, not inferred
- Repository `leedukyoung74-wq/govradar-site` is **public** (GitHub repository metadata). GitHub standard hosted runners are currently free for public repositories, but GitHub itself documents that scheduled workflow dispatch may be **delayed or dropped**. No timetable or 24/7 guarantee follows from adding cron triggers.
- The older `main:.github/workflows/schedule.yml` planned AM 06:10 KST (`10 21 * * *`) and PM 17:10 KST (`10 8 * * *`). The owner saw scheduled shells 2026-12-01 06:18 KST and 18:51 KST with internal daily child `SKIPPED` due to former slot/preflight bug. `#419` changed schedule classification to **actual KST run time**, but its next real-run outcome remains unproven.
- The last independently observed `data:feeds/tenders.json` update was 2026-12-01T13:48Z (1197 items); `feeds/today.json` was 13:54Z (1071 open, 126 stale), via owner-only recovery. Do not attribute it to automatic `schedule` events. `#415` collector stale guard merged to `src` at 2026-12-01T14:50:32Z, **after** this public snapshot, so it has no demonstrated live-data effect yet.

## 2. Additional independent fallback and scope

| Trigger type | Schedule / initiator | Meaning |
| --- | --- | --- |
| Main AM | 06:10 KST (`schedule.yml`) | Normal daily attempt; source already exists |
| Main PM | 17:10 KST (`schedule.yml`) | Normal daily attempt; source already exists |
| Backup AM (NEW) | 08:47 KST = previous UTC day 23:47 (`47 23 * * *`) | Check *missing* AM publication only; gated read-only preflight before any collector |
| Backup PM (NEW) | 18:47 KST = same UTC day 09:47 (`47 9 * * *`) | Check *missing* PM publication only; gated read-only preflight before any collector |
| Hourly watch completion (existing) | GitHub `workflow_run` | Extra best-effort recovery trigger even when backup cron is missed |
| Manual/external `workflow_dispatch` (NEW) | `publish=false` by default | Operator can run guarded diagnosis without data write; explicit `publish=true` only if independently due |
| Authorised owner issue-comment (existing) | exact issue #80 command | Does not bypass due, cooldown, source freshness or 2/day cap |
| Unrelated issue comments (no-op) | `issue_comment` | Still generate GitHub skipped shells; now assigned separate `comment-noise` workflow-concurrency lane to avoid queuing live recovery |

**No new Cloudflare deployment, token, paid API, customer workflow or data modification** is part of this PR. Independent backup is still hosted by GitHub and is **not an independent provider failure domain**.

## 3. Invariant checklist / release blockers

1. **Before merge:** GitHub Actions `review_offline` = all deterministic tests pass (current PR head 47 tests at run 46769349013, plus live GET-only GitHub filtered-history schema check PASS). Review YAML syntax and exact cron/KST mapping. No published data writes or external provider calls during PR test.
2. **Exclusive data writer:** production `src:.github/workflows/feeds.yml` keeps `concurrency: feeds-live` and `cancel-in-progress:false`, so primary/backup cannot both write `data` at the same time. Examine latest `src` before release.
3. **True due proof:** both `data/feeds/tenders.json.updated` and `data/feeds/today.json.updated` are present, UTC aware, no future skew and agree on KST slot. Morning success does not suppress a missed PM attempt. Per-KST-day fallback cap = 2 actual refresh attempts, cooldown = 3h, deny overlapping active scheduled jobs. A workflow-shell success with `refresh:SKIPPED` is **not** a refresh attempt.
4. **No blind metadata:** the schedule history is bounded; recovery history uses GitHub status/conclusion filters to exclude unrelated `SKIPPED` shells, with bounded page reads and fail-closed saturation handling. Completed fallback children require bounded job-metadata readback. If the filtered API fails, report **blocked**, not success.
5. **Manual dry-run:** `workflow_dispatch` without `publish=true` can produce a positive due report but must **never** start `refresh`. Manual publish (if explicitly set) still consumes the same 2/day cap and cooldown; it cannot force an otherwise redundant run.
6. **AM release proof:** by the first *actual* next-day successful completion, identify exact action run ID and check `preflight_daily` / `daily` / backup `due` / `refresh` job-level results. After an actual collector, compare published `tenders.json`, `today.json`, `cty/_summary.json`, `awards.json` timestamps and counts. **No inferred success from a green shell**.
7. **PM release proof:** require actual PM `tenders.json` and `today.json` publication at or after 17:00 KST, not only a 17:10 schedule event or earlier AM output. Compare source-status `last_success` and agent data for age and provider errors.
8. **Stale guard truth:** after `#415` merge, check carried records' `stale_since`, verify grade, maximum 48-hour age, urgency disabled, no repeated grace reset. The 126 pre-merge stale rows are **baseline**, not proof of fix.
9. **Live presentation:** GET the actual `https://radar.wmm-hoa.com/ko/` and `/en/` pages and run a browser with JavaScript to read published KPI and official source states. Confirm all seven `ko/en/es/fr/ar/vi/id` if publishing labels change. A 200 HTML response alone does not prove JS readback or current source data.
10. **Run over real cycles:** require >=2 consecutive KST days with both AM and PM public data freshness and independently attributed parent and child run outcomes. Do not claim a 5/15-minute or 24/7 SLA from GitHub cron alone.
11. **Rollback:** retain original `main` SHA and GitHub Action logs; if an incident occurs, revert only the reviewed PR commit on `main`, leave `data` historical evidence intact and immediately flag `NO VERIFIED BACKUP`. Never force-push, delete production data, or expose API tokens in incident comments.
12. **Financial perimeter:** GitHub public standard hosted runner/zero-paid API policy only. Existing `DAPA_KEY` and `SAM_KEY` optional; no new billable endpoint, auto-recharge, payment or member entitlement activation. Verify account visibility/limits before any new vendor service.

## 4. Current evidence labels

- **TESTED:** backup due-check and KST mapping logic with 47 offline no-network tests; GET-only filtered GitHub metadata probe PASS (0 real same-KST-day fallback runs); review run https://github.com/leedukyoung74-wq/govradar-site/actions/runs/46769349013.
- **BEFORE MERGE:** new independent 08:47/18:47 KST crons, manual default-OFF dispatch, filtered GH run history, isolated GitHub comment-noise lane are in branch `review/pm-fallback-after-1830-20261201` targeting `main`. AFTER MERGE: confirm activated workflow, independently check each future scheduled run, and validate new data branch publications.
- **DEPLOYED EXISTING:** original main schedules and owner-only recovery pathways, but historical event counts do not support a reliability guarantee.
- **NOT VERIFIED:** a production post-merge automatic fallback firing, new `data` timestamp, any real future retry behavior, and an external Cloudflare recovery trigger.
