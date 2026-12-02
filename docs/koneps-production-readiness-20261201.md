# KONEPS production readiness — review only (2026-12-01)

**Status: NOT READY. No key, live endpoint, collection job, data write, cron or membership/payment enabled by this document.**

This register distinguishes synthetic contract readiness from genuine national procurement coverage. The goal is a reliable official-source view without false "all Korea" claims, secret leakage, rate-limit violations or owner-paid activation.

## Grounded status and mandatory release gates

| Gate | Evidence now | Required before a production claim |
| --- | --- | --- |
| Official dataset/schema | Official [G2B public procurement notices service](https://www.data.go.kr/data/15129394/openapi.do) and owner-only `main:ops/wmm_koneps_bounded_probe.py` (goods/services/works/foreign operation names). Draft `tools/koneps_offline_contract.py` accepts JSON and bounded XML with synthetic tests. | Actual owner-authorized **read-only** test of all intended operations; signed-off key entitlement, `resultCode`, real fields and category-specific samples; never print keys or raw gateway bodies |
| Date window / cost | Data portal changed max query window to 7 days on 2026-11-10. Pure planner enforces <=7 **inclusive KST** days, max five windows per category. | Enforce HTTP request/pagination budgets and provider terms/quota in a separately reviewed actual collector; 429/403 must NOT be reported SUCCESS |
| Actual code registration | `src:tools/feed_tenders.py` `SRC_NAME` contains DAPA/SAM and other providers but **no KONEPS**. This draft adapter is not imported into `feeds.yml`. | Add explicit KONEPS source mapping, independent source health and accepted notice grading only after real API proof |
| Public URL/safety QA | `main:.github/workflows/wmm_operations_watch.yml` `_known_sources` presently checks six tender hosts but **not** `www.g2b.go.kr`. No KONEPS records exist in current live tenders feed. | Update main watcher official-host allowlist with targeted tests **before** any KONEPS record enters published `data:feeds/tenders.json`; otherwise new valid KR notices would cause global health-check FAIL |
| Website 7 languages | `src:pages3.py` / `live:public/{ko,en,es,fr,ar,vi,id}/index.html` source-flag map lacks `KONEPS (Korea)`. | Add KR flag and separate current/provenance disclosure, run 7 language Chromium GET/JS/mobile verification |
| Truthfulness | `DAPA (Korea)` is historical-only sample with 0 verified current bids; KONEPS is a distinct dataset. Offline adapter emits `verify:search`, `status:PARTIAL`, `verified_live_api:false`. | Maintain source-specific `PARTIAL` for bounded pages, individual notice recheck, dated verified-deadline provenance; do not claim complete Korean bid coverage |
| Release / operational owner | PR #429 is DRAFT and unmerged, parser tests are synthetic. No authorized KONEPS execution in public data. | Explicit owner review, CI passed, no paid API/autocharge, start read-only, compare source/ingestion/data/live homepage timestamps, then separately decide on controlled publication |
| Rate-limit and recovery | Scheduled GitHub Actions skip/delay exists (see #378/#430). | No cron or automated retries until published-data proof, bounded 429 backoff, nonduplication and source-specific recovery are reviewed |

## Acceptance evidence (all required, never inferred)

1. Capture redacted KONEPS official live response metadata: operation, HTTP status, official resultCode, page/total counts, schema field names, date-window boundaries; **no key, raw URLs containing keys, titles or customer information**.
2. Verify provider authorizations are not just DAPA archive access; the two keys are not interchangeable. Distinguish allowed free quota from any chargeable endpoint; no automatic paid activation.
3. Show `data:feeds/sources_status.json` new `KONEPS (Korea)` entry and `data:feeds/tenders.json` records with matching provider-original links, correct KST deadlines and source-revision IDs. Zero valid notices is acceptable if an official empty result genuinely supports it, but not evidence of national completeness.
4. Verify hourly main watcher official-host allowlist and public source disclosure; do not merge source mapping if watcher rejects it.
5. Run existing offline suite + 7-language real Chromium GET-only KPI readback. Log actual publication commit and site data age after deployment; do not substitute a skipped scheduled job with a successful workflow shell.
6. Record owner sign-off and costs ($0 additional), rollback instructions, access logs and provider quota. Preserve all existing customer payments OFF.

## Current verified change set
- `tools/koneps_offline_contract.py` offers fail-closed JSON/XML parsing of a bounded <=450,000-byte provider response, safe G2B host checks, expired/cancelled omission and 7-day query planning. It never initiates HTTP.
- `tests/test_koneps_offline_contract.py` contains synthetic-only success/failure/XXE/URL/window/schema tests.
- [Draft PR #429](https://github.com/leedukyoung74-wq/govradar-site/pull/429) / [Tracking issue #428](https://github.com/leedukyoung74-wq/govradar-site/issues/428).
