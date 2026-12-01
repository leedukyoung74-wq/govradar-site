// WMM GOV RADAR — review-only free Cloudflare scheduled watchdog.
// No HTTP handler, no customer access, no source edits. Deployment OFF by default.
// The only optional side effect is a bounded GitHub workflow_dispatch for an EXISTING
// official-source recovery workflow after source and cooldown checks.
const ROOT = "https://raw.githubusercontent.com/leedukyoung74-wq/govradar-site/data/hz/";
const API = "https://api.github.com/repos/leedukyoung74-wq/govradar-site/actions/workflows/wmm_official_gap_recovery.yml/";
const PATHS = ["official.json", "nws_active.json", "cisa_kev.json"];
const MAX_BYTES = 150000;
const MAX_GITHUB_METADATA_BYTES = 400000; // GitHub 20 full run records may exceed 150 KB
const MIN_REDISPATCH_MS = 45 * 60000;
const CLOCK_SKEW_MS = 5 * 60000;
function parseStamp(value, assumeKst) {
  if (typeof value !== "string") return NaN;
  if (assumeKst && /^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?$/.test(value)) value += "+09:00";
  if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value)) return NaN;
  return Date.parse(value);
}
export function assess(data, now) {
  const h = data?.official?.sources?.usgs;
  const n = data?.nws?.source_health;
  const c = data?.cisa?.source_health;
  if (!h || !n || !c || typeof now !== "number" || !Number.isFinite(now))
    return { status: "UNKNOWN_MISSING_SOURCE_HEALTH" };
  const stamps = [
    parseStamp(data.official.usgs_fast_checked, true),
    parseStamp(n.last_ok, false), parseStamp(c.last_ok, false), parseStamp(h.last_ok, true)
  ];
  if (stamps.some(x => !Number.isFinite(x))) return { status: "UNKNOWN_SOURCE_TIMESTAMPS" };
  if (stamps.some(x => x > now + CLOCK_SKEW_MS))
    return { status: "BLOCKED_FUTURE_SOURCE_TIMESTAMP" };
  const age = stamps.map(x => Math.round((now - x) / 60000));
  return {
    status: "KNOWN_SOURCE_TIMESTAMPS",
    ages_minutes: { usgs: age[0], nws: age[1], cisa: age[2] },
    needs_recovery: {
      usgs: age[0] >= 35 || age[3] >= 35 || h.ok !== true,
      nws_cisa: age[1] >= 75 || age[2] >= 480 || n.ok !== true || c.ok !== true || n.stale === true || c.stale === true
    }
  };
}
async function jsonGet(url, fetcher, headers, limit = MAX_BYTES) {
  const res = await fetcher(url, {method:"GET", headers:headers || {"Accept":"application/json"},
                                  redirect:"error", signal:AbortSignal.timeout(12000)});
  if (res.status !== 200) throw Error("non_200");
  const len = Number(res.headers?.get("content-length") || "0");
  if (!Number.isFinite(len) || len < 0 || len > limit) throw Error("body_too_large");
  // Cloudflare Free has a tight CPU/memory budget. A missing/untruthful
  // Content-Length must NEVER cause an unbounded res.text() allocation.
  // Limit actual wire bytes even when Unicode has fewer JS string chars.
  if (!res.body || typeof res.body.getReader !== "function")
    throw Error("response_body_unreadable");
  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8", {fatal:true});
  let bytes = 0, raw = "";
  try {
    while (true) {
      const next = await reader.read();
      if (next.done) break;
      if (!(next.value instanceof Uint8Array)) throw Error("invalid_stream_chunk");
      bytes += next.value.byteLength;
      if (bytes > limit) throw Error("body_too_large");
      raw += decoder.decode(next.value, {stream:true});
    }
    raw += decoder.decode();
  } catch (err) {
    try { await reader.cancel(); } catch {}
    throw err;
  } finally {
    reader.releaseLock();
  }
  return JSON.parse(raw);
}
function jsonHeaders(token) {
  return {"Authorization":"Bearer " + token,
          "Accept":"application/vnd.github+json",
          "X-GitHub-Api-Version":"2022-11-28",
          "User-Agent":"WMM-GOVRADAR-free-watchdog/0.1"};
}
export async function run(env, fetcher = fetch, now = Date.now()) {
  const report = { status:"BLOCKED", checked_at_utc:new Date(now).toISOString(),
                   mode:"OFF_BY_DEFAULT", public_snapshot_get_requests:0, official_agency_api_calls:0,
                   live_ingestion_changed:false, customer_posts:0,
                   paid_api_calls:0, workflow_dispatch_accepted:false };
  let data;
  try {
    const replies = await Promise.all(PATHS.map(path => jsonGet(ROOT+path, fetcher)));
    data = {official:replies[0], nws:replies[1], cisa:replies[2]};
    report.public_snapshot_get_requests = PATHS.length;
  } catch {
    report.status = "BLOCKED_UNVERIFIED_SOURCE_FETCH";
    return report;
  }
  const check = assess(data, now);
  report.source_health = check;
  if (check.status !== "KNOWN_SOURCE_TIMESTAMPS") {
    report.status = "BLOCKED_UNVERIFIED_SOURCE_TIMESTAMP";
    return report;
  }
  if (!check.needs_recovery.usgs && !check.needs_recovery.nws_cisa) {
    report.status = "FRESH_NO_DISPATCH";
    return report;
  }
  if (env?.ENABLE_DISPATCH !== "true") {
    report.status = "STALE_READ_ONLY_DISABLED";
    return report;
  }
  const token = env?.GITHUB_ACTIONS_TOKEN;
  if (typeof token !== "string" || !token) {
    report.status = "BLOCKED_MISSING_DISPATCH_TOKEN";
    return report;
  }
  const headers = jsonHeaders(token);
  let records;
  try {
    const response = await jsonGet(API+"runs?per_page=20",fetcher,headers,MAX_GITHUB_METADATA_BYTES);
    records = response.workflow_runs;
    if (!Array.isArray(records)) throw Error("invalid_metadata");
  } catch {
    report.status = "BLOCKED_NO_GITHUB_COOLDOWN_EVIDENCE";
    return report;
  }
  // Skipped issue_comment runs are NOT actual recovery attempts.
  // Malformed history is not evidence that dispatch can safely proceed.
  const acceptable = new Set(["completed","in_progress","queued","waiting","pending","requested"]);
  const recents = records.map(x => ({
    at:parseStamp(x?.created_at,false), state:x?.status, conclusion:x?.conclusion
  }));
  if (!recents.length || recents.some(x => !Number.isFinite(x.at) ||
      x.at > now + CLOCK_SKEW_MS || !acceptable.has(x.state))) {
    report.status = "BLOCKED_UNTRUSTED_GITHUB_RUN_HISTORY";
    return report;
  }
  if (recents.some(x => x.state !== "completed")) {
    report.status = "COOLDOWN_OR_ACTIVE_RUN";
    return report;
  }
  const credible = recents.filter(x => x.conclusion && x.conclusion !== "skipped");
  if (!credible.length) {
    report.status = "BLOCKED_NO_ACTUAL_RECOVERY_HISTORY";
    return report;
  }
  if (credible.some(x => now-x.at >= -CLOCK_SKEW_MS && now-x.at < MIN_REDISPATCH_MS)) {
    report.status = "COOLDOWN_OR_ACTIVE_RUN";
    return report;
  }
  try {
    const resp = await fetcher(API+"dispatches",{
      method:"POST",
      headers:{...headers, "Content-Type":"application/json"},
      redirect:"error",
      signal:AbortSignal.timeout(12000),
      body:JSON.stringify({ref:"main",inputs:{publish:true,force:false}})
    });
    if (resp.status !== 204 && resp.status !== 200) throw Error("dispatch_not_accepted");
    report.status = "WORKFLOW_DISPATCH_ACCEPTED_NOT_PUBLISHED";
    report.workflow_dispatch_accepted = true;
  } catch {
    report.status = "BLOCKED_WORKFLOW_DISPATCH_FAILED";
  }
  // Never log token, URL query, response text, or real notices.
  return report;
}
export default {
  scheduled(controller, env, ctx) {
    // Human-auditable but redacted status. No token, URL, response body, or
    // original source records are logged; Cron acceptance ≠ published data.
    ctx.waitUntil(run(env).then((r) => {
      console.log(JSON.stringify({
        check:"GOVRADAR_CRON_READ_ONLY_OR_BOUNDED_TRIGGER",
        at:r.checked_at_utc,
        status:r.status,
        source_age_minutes:r.source_health?.ages_minutes || null,
        public_snapshot_get_requests:r.public_snapshot_get_requests,
        official_agency_api_calls:0,
        workflow_dispatch_accepted:r.workflow_dispatch_accepted
      }));
    }).catch(() => {
      console.error("GOVRADAR_CRON_BLOCKED_UNEXPECTED_ERROR");
    }));
  }
};