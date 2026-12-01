# GOV RADAR zero-paid backup cron candidate — REVIEW ONLY

This folder is a **not-deployed prototype**, NOT an enabled Cloudflare service.
One Cloudflare Worker cron checks the **public existing** GitHub data snapshots
every ~15 minutes and, only when stale AND explicitly enabled, requests the
existing reviewed GitHub recovery workflow through workflow_dispatch.
The GitHub workflow still independently checks source freshness/cooldowns
before any data mutation. No source files, customer records, payments,
membership rights, API credentials, or actual website are modified by this package.

## Non-negotiable rollout gates
1. Operator checks Cloudflare account is on **Workers Free** with spare cron trigger
   slot (Free supports 5 per account), request and CPU quota; existing triggers must
   not be displaced. Never switch to Workers Paid or turn on auto-billing.
   Cloudflare Free scheduled invocations have **10 ms CPU time**: verify actual
   CPU use before keeping this live. Free is not a real-time SLA.
2. Operator approves a short-lived fine-grained GitHub token scoped ONLY to
   the GOV RADAR repository, with Actions (write) permission. Store only as a
   Cloudflare Worker **secret** named GITHUB_ACTIONS_TOKEN; never commit,
   email, print, encode in a URL, or paste it into public issues. Configure token
   expiration and rotation. Token is not included in this repository.
3. Default ENABLE_DISPATCH = false: only safe public GET checks; no workflow
   dispatch is possible even if code were mistakenly deployed.
4. Independently review the exact existing workflow dispatch target:
   wmm_official_gap_recovery.yml, ref main, inputs publish=true, force=false.
   Verify repo workflow policy, on-call ownership, concurrency, GitHub Actions
   remaining free quota, Cloudflare Workers quotas and account protections.
5. Test Node offline first: node --test ops/cloudflare-watchdog/worker.test.mjs.
   Run 48h read-only Cron monitoring; only after written approval set
   ENABLE_DISPATCH = true and install secret. Observe 48h run/cooldown/recovery
   logs and prove an actual published data readback. Do not claim 5-minute SLA.
6. Failure is fail-closed: unknown timestamps, explicit stale source flags,
   missing source responses, invalid/future GitHub metadata, missing token, or
   active/recent genuine recovery workflows prevent dispatch. Completed/skipped
   `issue_comment` workflow runs are ignored as **no real recovery occurred**.
   A list made entirely of skipped runs BLOCKS dispatch until there is reliable
   genuine recovery history; it never guesses that the cooldown is clear.
   The 20-run GitHub metadata response has a separately capped 400 KB limit
   (public hazard JSON remains at 150 KB). A larger response blocks dispatch.
7. This is NOT durable exactly-once orchestration. Two Cloudflare invocations
   racing before GitHub exposes a new run could issue duplicates. Do not enable
   dispatch without a separate operator-approved durable idempotency mechanism,
   or strong evidence from a 48h staged execution that such races are bounded.
   The backup can fail closed, which is safer than duplicating official writes.
   Independently review any future new source or dispatch target.

## Architecture boundary
- Cloudflare is a **backup trigger**; original GH Actions + official feed
  writers remain unchanged. It does not replace or disable GitHub schedules.
- Cloudflare cron takes UTC time. Short network waiting does not consume CPU
  but JSON parsing does; CPU may exceed the 10ms free cap on an account.
- Public source timestamps are distinct from source event/issue time,
  published site render, cron invocation, and verified individual tenders.
- GitHub Actions returns dispatch acceptance, NOT confirmation that the
  downstream data collection or public site update succeeded.
- No HTTP request handler is exported; this Worker cannot be invoked over
  a public HTTP endpoint.

Official references: Cloudflare Worker Limits / Cron Triggers / Secrets,
GitHub REST create workflow dispatch. This package contains no deployment
credentials or connected Cloudflare account access.
