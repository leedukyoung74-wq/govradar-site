import test from "node:test";
import assert from "node:assert/strict";
import watchdog, {assess,run} from "./worker.mjs";
const NOW = Date.parse("2026-12-01T04:20:00Z");
const old = {
  official:{sources:{usgs:{ok:true}},usgs_fast_checked:"2026-12-01T11:00"},
  nws:{source_health:{ok:true,last_ok:"2026-12-01T02:00:00Z"}},
  cisa:{source_health:{ok:true,last_ok:"2026-11-30T14:00:00Z"}}
};
const fresh = {
  official:{sources:{usgs:{ok:true}},usgs_fast_checked:"2026-12-01T13:15"},
  nws:{source_health:{ok:true,last_ok:"2026-12-01T04:15:00Z"}},
  cisa:{source_health:{ok:true,last_ok:"2026-12-01T04:15:00Z"}}
};
const URL="https://api.github.com/repos/leedukyoung74-wq/govradar-site/actions/workflows/wmm_official_gap_recovery.yml/";
function fixtures(data, runs=[]) {
  const seen=[];
  const fetcher=async (url, options={}) => {
    seen.push({url,method:options.method||"GET",
               auth:!!options.headers?.Authorization,
               body:options.body||null});
    if (url.includes("/data/hz/")) {
      const key=url.split("/").at(-1);
      const value=key==="official.json" ? data.official :
                  key==="nws_active.json" ? data.nws : data.cisa;
      return new Response(JSON.stringify(value),{status:200});
    }
    if(url===URL+"runs?per_page=10")
      return new Response(JSON.stringify({workflow_runs:runs}),{status:200});
    if(url===URL+"dispatches")
      return new Response(null,{status:204});
    return new Response("unknown endpoint",{status:404});
  };
  return {fetcher,seen};
}
test("staleness checks use KST only for the naive USGS timestamp",()=>{
  const p=assess(old,NOW);
  assert.equal(p.status,"KNOWN_SOURCE_TIMESTAMPS");
  assert.equal(p.needs_recovery.usgs,true);
  assert.equal(p.needs_recovery.nws_cisa,true);
});
test("healthy sources never invoke GitHub or post",async()=>{
  const m=fixtures(fresh);const r=await run({ENABLE_DISPATCH:"true",GITHUB_ACTIONS_TOKEN:"TEST"},m.fetcher,NOW);
  assert.equal(r.status,"FRESH_NO_DISPATCH");
  assert.equal(m.seen.length,3);
  assert.equal(r.public_snapshot_get_requests,3);
  assert.equal(r.official_agency_api_calls,0);
  assert.ok(m.seen.every(x=>x.method==="GET" && !x.auth));
});
test("default OFF refuses stale-source dispatch",async()=>{
  const m=fixtures(old);const r=await run({},m.fetcher,NOW);
  assert.equal(r.status,"STALE_READ_ONLY_DISABLED");
  assert.equal(m.seen.length,3);
});
test("missing GH token blocks dispatch",async()=>{
  const m=fixtures(old);const r=await run({ENABLE_DISPATCH:"true"},m.fetcher,NOW);
  assert.equal(r.status,"BLOCKED_MISSING_DISPATCH_TOKEN");
  assert.equal(m.seen.length,3);
});
test("recent GitHub run enforces cooldown",async()=>{
  const m=fixtures(old,[{created_at:"2026-12-01T04:00:00Z",status:"completed"}]);
  const r=await run({ENABLE_DISPATCH:"true",GITHUB_ACTIONS_TOKEN:"TEST"},m.fetcher,NOW);
  assert.equal(r.status,"COOLDOWN_OR_ACTIVE_RUN");
  assert.equal(m.seen.filter(x=>x.method==="POST").length,0);
});
test("old run allows only known recovery workflow_dispatch",async()=>{
  const m=fixtures(old,[{created_at:"2026-12-01T02:00:00Z",status:"completed"}]);
  const r=await run({ENABLE_DISPATCH:"true",GITHUB_ACTIONS_TOKEN:"TEST"},m.fetcher,NOW);
  assert.equal(r.status,"WORKFLOW_DISPATCH_ACCEPTED_NOT_PUBLISHED");
  const posts=m.seen.filter(x=>x.method==="POST");
  assert.equal(posts.length,1);assert.equal(posts[0].url,URL+"dispatches");
  assert.deepEqual(JSON.parse(posts[0].body),{ref:"main",inputs:{publish:true,force:false}});
  assert.equal(r.live_ingestion_changed,false);
  assert.equal(JSON.stringify(r).includes("TEST"),false);
});
test("unknown source timestamp fails closed",async()=>{
  const bad=structuredClone(old);bad.nws.source_health.last_ok="not-a-date";
  const m=fixtures(bad);
  const r=await run({ENABLE_DISPATCH:"true",GITHUB_ACTIONS_TOKEN:"TEST"},m.fetcher,NOW);
  assert.equal(r.status,"BLOCKED_UNVERIFIED_SOURCE_TIMESTAMP");
  assert.equal(m.seen.length,3);
});
test("future timestamps fail closed",()=>{
  const bad=structuredClone(old);bad.official.usgs_fast_checked="2026-12-02T15:00";
  assert.equal(assess(bad,NOW).status,"BLOCKED_FUTURE_SOURCE_TIMESTAMP");
});
test("active GitHub run never dispatches",async()=>{
  const m=fixtures(old,[{created_at:"2026-11-30T04:00:00Z",status:"in_progress"}]);
  const r=await run({ENABLE_DISPATCH:"true",GITHUB_ACTIONS_TOKEN:"TEST"},m.fetcher,NOW);
  assert.equal(r.status,"COOLDOWN_OR_ACTIVE_RUN");assert.equal(m.seen.filter(x=>x.method==="POST").length,0);
});
test("GitHub API GET failure blocks writes",async()=>{
  const m=fixtures(old);const original=m.fetcher;
  m.fetcher=async(url,options)=>url===URL+"runs?per_page=10"?
      new Response("blocked",{status:403}):original(url,options);
  const r=await run({ENABLE_DISPATCH:"true",GITHUB_ACTIONS_TOKEN:"TEST"},m.fetcher,NOW);
  assert.equal(r.status,"BLOCKED_NO_GITHUB_COOLDOWN_EVIDENCE");
  assert.equal(m.seen.filter(x=>x.method==="POST").length,0);
});
test("scheduled handler writes only redacted summary and uses waitUntil",async()=>{
  const originalFetch=globalThis.fetch;
  const originalLog=console.log;
  const originalNow=Date.now;
  const {fetcher}=fixtures(fresh);
  const captured=[];
  const tasks=[];
  try {
    globalThis.fetch=fetcher;
    Date.now=()=>NOW;
    console.log=(str)=>captured.push(str);
    watchdog.scheduled({}, {}, {waitUntil(p){tasks.push(p);}});
    assert.equal(tasks.length,1);
    await Promise.all(tasks);
    assert.equal(captured.length,1);
    const logged=JSON.parse(captured[0]);
    assert.equal(logged.status,"FRESH_NO_DISPATCH");
    assert.equal(logged.public_snapshot_get_requests,3);
    assert.equal(logged.official_agency_api_calls,0);
    assert.equal(logged.workflow_dispatch_accepted,false);
    assert.ok(!captured[0].includes("GITHUB_ACTIONS_TOKEN"));
  } finally {
    globalThis.fetch=originalFetch;
    Date.now=originalNow;
    console.log=originalLog;
  }
});
