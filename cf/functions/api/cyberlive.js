// 사이버 공격 실시간 소식 (2026-11-22 대표 요청) — 10분마다 원 출처에서 새로 받아 캐시
//  1) ransomware.live: 랜섬웨어 조직이 유출 사이트에 올린 피해 주장 (사실 확인 전). 피해 기관 이름·유출 링크·본문은 싣지 않고 나라·업종·조직·날짜만.
//  2) 미국 CISA KEV: 실제 공격에 쓰인 것이 확인된 취약점 (최근 추가분)
//  3) 각국 침해대응센터(CERT) 공식 경보 — 한국 KISA 보안공지·일본 JPCERT 주의환기·프랑스 CERT-FR·영국 NCSC (2026-12-01, 무료 공개 RSS)
//  4) abuse.ch Feodo Tracker — 봇넷 지휘서버(C2) 공개 차단 목록, 나라·악성코드·상태만 (IP 주소는 싣지 않음)
import { CENT } from "./_cent.js";
const TTL = 600;
const recordArray = a => Array.isArray(a) && a.every(x => x && typeof x === "object" && !Array.isArray(x));
function resultRows(payload, key, emptyStates) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) return null;
  const rows = payload[key];
  if (payload.query_status === "ok") return recordArray(rows) ? rows : null;
  if (emptyStates.includes(payload.query_status) && (rows == null || (Array.isArray(rows) && rows.length === 0))) return [];
  return null;
}
const J = (o, s) => new Response(JSON.stringify(o), { status: s || 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=300", "access-control-allow-origin": "*" } });
async function rw() {
  const r = await fetch("https://api.ransomware.live/v2/recentvictims", { headers: { "user-agent": "GOV-RADAR/1.0 (+https://radar.wmm-hoa.com)", accept: "application/json" } });
  if (!r.ok) throw new Error("rw " + r.status);
  const a = await r.json(), since = Date.now() - 7 * 864e5, out = [];
  if (!recordArray(a)) throw new Error("rw_schema");
  for (const v of a) {
    const d = v.discovered || v.attackdate || v.published; const t = Date.parse(d);
    if (!t || t < since) continue;
    const c = String(v.country || "").toUpperCase().slice(0, 2), p = CENT[c];
    out.push({ t, c, s: (String(v.activity || "") === "Not Found" ? "" : String(v.activity || "")).slice(0, 60), g: String(v.group || v.group_name || "").slice(0, 40), la: p ? p[0] : null, lo: p ? p[1] : null });
  }
  out.sort((x, y) => y.t - x.t);
  return out.slice(0, 120);
}
async function kev() {
  const r = await fetch("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json", { headers: { "user-agent": "GOV-RADAR/1.0", accept: "application/json" } });
  if (!r.ok) throw new Error("kev " + r.status);
  const j = await r.json();
  if (!j || !recordArray(j.vulnerabilities)) throw new Error("kev_schema");
  return j.vulnerabilities.sort((a, b) => (b.dateAdded || "").localeCompare(a.dateAdded || "")).slice(0, 15)
    .map(v => ({ d: v.dateAdded, id: v.cveID, v: v.vendorProject, p: v.product, n: v.vulnerabilityName, r: v.knownRansomwareCampaignUse === "Known" }));
}
const CERTS = [
  ["KR", "KISA", "https://www.boho.or.kr/kr/rss.do?bbsId=B0000133"],
  ["JP", "JPCERT/CC", "https://www.jpcert.or.jp/rss/jpcert.rdf"],
  ["FR", "CERT-FR", "https://www.cert.ssi.gouv.fr/alerte/feed/"],
  ["GB", "NCSC", "https://www.ncsc.gov.uk/api/1/services/v1/report-rss-feed.xml"]
];
const X = (it, tag) => { const m = it.match(new RegExp("<" + tag + "[^>]*>\\s*(?:<!\\[CDATA\\[)?([\\s\\S]*?)(?:\\]\\]>)?\\s*</" + tag + ">")); return m ? m[1].trim() : ""; };
const DEC = s => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
async function cert1([c, org, url]) {
  const r = await fetch(url, { headers: { "user-agent": "Mozilla/5.0 (compatible; GOV-RADAR/1.0; +https://radar.wmm-hoa.com)", accept: "application/rss+xml, application/xml, text/xml" }, redirect: "follow" });
  if (!r.ok) throw new Error(org + " " + r.status);
  const xml = await r.text(), out = [], since = Date.now() - 45 * 864e5;
  for (const it of xml.match(/<item[\s>][\s\S]*?<\/item>/g) || []) {
    const t = Date.parse(X(it, "pubDate") || X(it, "dc:date")), u = DEC(X(it, "link"));
    if (!t || t < since || !/^https:\/\//.test(u)) continue;
    out.push({ t, c, o: org, n: DEC(X(it, "title")).slice(0, 160), u });
  }
  return out;
}
async function certs() {
  const rs = await Promise.allSettled(CERTS.map(cert1)), all = [], ok = {};
  rs.forEach((r, i) => { ok[CERTS[i][1]] = r.status === "fulfilled"; if (r.status === "fulfilled") all.push(...r.value); });
  if (!all.length) throw new Error("cert none");
  all.sort((a, b) => b.t - a.t);
  // 기관마다 최대 4건 — 주간 보고가 많은 곳이 목록을 독차지하지 않게. JPCERT 는 '注意喚起'(공식 경보) 우선.
  const per = {}, pick = [];
  for (const x of all.filter(x => x.o !== "JPCERT/CC" || /^注意喚起/.test(x.n)).concat(all.filter(x => x.o === "JPCERT/CC" && !/^注意喚起/.test(x.n)))) {
    if ((per[x.o] = (per[x.o] || 0) + 1) <= 4) pick.push(x);
  }
  pick.sort((a, b) => b.t - a.t);
  return { items: pick.slice(0, 16), ok };
}
async function c2() {
  const r = await fetch("https://feodotracker.abuse.ch/downloads/ipblocklist.json", { headers: { "user-agent": "GOV-RADAR/1.0", accept: "application/json" } });
  if (!r.ok) throw new Error("feodo " + r.status);
  const a = await r.json(), by = {};
  if (!recordArray(a)) throw new Error("feodo_schema");
  for (const x of a) {
    const c = String(x.country || "").toUpperCase().slice(0, 2) || "??", k = c + "|" + String(x.malware || "").slice(0, 30);
    const q = by[k] || (by[k] = { c, m: String(x.malware || "").slice(0, 30), n: 0, on: 0, last: "" });
    q.n++; if (x.status === "online") q.on++; if (String(x.last_online || "") > q.last) q.last = String(x.last_online || "").slice(0, 10);
  }
  const list = Object.values(by).sort((p, q) => q.on - p.on || q.n - p.n);
  return { total: a.length, online: list.reduce((s, q) => s + q.on, 0), list: list.slice(0, 12) };
}
// 5) 미국 CISA CSAF 공식 보안 권고 (2026-12-01) — github.com/cisagov/CSAF 공개 파일(TLP:WHITE "Disclosure is not limited").
//    changes.csv 로 최근 바뀐 문서를 찾아 ID·판·날짜·제목·CVE·최고 위험점수·공식 원문 링크만. 60분 캐시. 전체 Advisories RSS 를 대신하지 않음.
const CSAF = "https://raw.githubusercontent.com/cisagov/CSAF/develop/csaf_files/";
const TP = v => Date.parse(String(v || "").trim().replace(/(\.\d{3})\d+/, "$1")) || 0;   // 마이크로초(6자리) 표기도 읽음
async function csaf() {
  const lists = await Promise.allSettled(["OT", "IT", "VA"].map(async k => {
    const r = await fetch(CSAF + k + "/white/changes.csv", { headers: { "user-agent": "GOV-RADAR/1.0" } });
    if (!r.ok) throw new Error("csaf " + k + " " + r.status);
    return (await r.text()).split(/\r?\n/).slice(0, 40).map(l => l.replace(/"/g, "").split(",")).filter(x => x.length >= 2 && /\.json$/.test(x[0])).map(x => ({ k, p: x[0], t: TP(x[1]) }));
  }));
  const seen = new Set(), pick = [];
  for (const x of lists.flatMap(l => l.status === "fulfilled" ? l.value : []).sort((a, b) => b.t - a.t)) {
    if (seen.has(x.p)) continue; seen.add(x.p); pick.push(x); if (pick.length >= 8) break;
  }
  if (!pick.length) throw new Error("csaf none");
  const docs = await Promise.allSettled(pick.map(async x => {
    const r = await fetch(CSAF + x.k + "/white/" + x.p, { headers: { "user-agent": "GOV-RADAR/1.0", accept: "application/json" } });
    if (!r.ok) throw new Error("doc " + r.status);
    const d = await r.json(), doc = d.document || {}, tr = doc.tracking || {}, vs = d.vulnerabilities || [];
    const tlp = ((doc.distribution || {}).tlp || {}).label;
    if (!/^(WHITE|CLEAR)$/i.test(String(tlp || ""))) throw new Error("tlp_missing_or_restricted");
    const sc = vs.flatMap(v => (v.scores || []).map(s => (s.cvss_v4 || s.cvss_v3 || {}).baseScore)).filter(n => typeof n === "number");
    const self = (doc.references || []).map(r => r.url || "").find(u => /^https:\/\/www\.cisa\.gov\//.test(u)) || ("https://github.com/cisagov/CSAF/blob/develop/csaf_files/" + x.k + "/white/" + x.p);
    return { id: String(tr.id || "").slice(0, 40), ver: String(tr.version || ""), t: TP(tr.current_release_date) || x.t, first: String(tr.initial_release_date || "").slice(0, 10),
      n: String(doc.title || "").slice(0, 140), cve: vs.map(v => v.cve).filter(Boolean).slice(0, 5), ncve: vs.length, max: sc.length ? Math.max(...sc) : null, k: x.k, u: self };
  }));
  const out = [], ids = new Set();
  for (const r of docs) if (r.status === "fulfilled" && r.value.id && !ids.has(r.value.id + "|" + r.value.ver)) { ids.add(r.value.id + "|" + r.value.ver); out.push(r.value); }
  if (!out.length) throw new Error("csaf_no_public_verified_documents");
  return out.sort((a, b) => b.t - a.t);
}

// 6) abuse.ch URLhaus·ThreatFox (2026-12-01) — 비밀값 ABUSECH_AUTH_KEY 를 런타임에서만 읽음(출력·저장·로그 금지).
//    abuse.ch FAQ: 영리 목적 사용은 유료 구독이 필요할 수 있음 → 상업적 공개 허용이 서면으로 확인되기 전까지 공개 표시 OFF(BLOCKED_TERMS).
//    공개를 켜려면 Pages 환경변수 ABUSECH_PUBLIC=1 (대표 확인 후). 켜져도 집계(종류·악성코드 이름·건수)만, IP·악성 URL·원시 IOC 는 싣지 않음.
async function abusech(env) {
  const key = env && env.ABUSECH_AUTH_KEY;
  if (!key) return { state: "CONFIG_REQUIRED" };
  const on = env.ABUSECH_PUBLIC === "1";
  if (!on) return { state: "BLOCKED_TERMS" };
  const H = { "Auth-Key": key, "user-agent": "GOV-RADAR/1.0", accept: "application/json" };
  const tf = await fetch("https://threatfox-api.abuse.ch/api/v1/", { method: "POST", headers: { ...H, "content-type": "application/json" }, body: JSON.stringify({ query: "get_iocs", days: 1 }) });
  if (tf.status === 401 || tf.status === 403) return { state: "AUTH_FAILED", http: tf.status };
  if (tf.status === 429) return { state: "RATE_LIMITED", http: 429, retry: tf.headers.get("retry-after") || "" };
  if (!tf.ok) return { state: "UPSTREAM_ERROR", http: tf.status };
  const j = await tf.json(), by = Object.create(null), kinds = Object.create(null);
  const tfRows = resultRows(j, "data", ["no_result"]);
  if (tfRows === null) return { state: "UPSTREAM_ERROR" };
  for (const x of tfRows) {
    const m = String(x.malware_printable || x.malware || "").slice(0, 40); by[m] = (by[m] || 0) + 1;
    const k = String(x.threat_type || "").slice(0, 30); kinds[k] = (kinds[k] || 0) + 1;
  }
  let uh = null;
  const u = await fetch("https://urlhaus-api.abuse.ch/v1/urls/recent/limit/500/", { method: "GET", headers: H });
  if (u.status === 401 || u.status === 403) return { state: "AUTH_FAILED", http: u.status };
  if (u.status === 429) return { state: "RATE_LIMITED", http: 429 };
  if (!u.ok) return { state: "UPSTREAM_ERROR", http: u.status };
  if (u.ok) { const uj = await u.json(), tags = Object.create(null); let on2 = 0;
    const urlRows = resultRows(uj, "urls", ["no_result", "no_results"]);
    if (urlRows === null || urlRows.some(x => x.tags != null && !Array.isArray(x.tags))) return { state: "UPSTREAM_ERROR" };
    for (const x of urlRows) { if (x.url_status === "online") on2++; for (const g of x.tags || []) tags[String(g).slice(0, 30)] = (tags[String(g).slice(0, 30)] || 0) + 1; }
    uh = { n: urlRows.length, online: on2, tags: Object.entries(tags).sort((a, b) => b[1] - a[1]).slice(0, 8) }; }
  const top = o => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 8);
  return { state: "OK", tf: { n: tfRows.length, malware: top(by), types: top(kinds) }, uh };
}
async function cached(url, ttl, fn) {
  const cache = caches.default, key = new Request(url), hit = await cache.match(key);
  if (hit) return hit.json();
  const v = await fn();
  await cache.put(key, new Response(JSON.stringify(v), { headers: { "content-type": "application/json", "cache-control": `public, max-age=${ttl}` } }));
  return v;
}

export async function onRequestGet(ctx) {
  const q = new URL(ctx.request.url).searchParams, env = ctx.env || {};
  // BM3·R6 감시용 상태만(자료 없음). 공개 상태 요청은 별도의 인증키 API 검사를 실행하지 않는다.
  if (q.get("status") === "1") {
    const main = await (await onMain(ctx, env)).json();
    const ab = main.abusech || { state: "UNVERIFIED" };
    const st = { at: main.at, sources: Object.fromEntries(Object.entries(main.ok).map(([k, v]) => [k, v])), counts: { rw: main.rw.length, kev: main.kev.length, cert: main.cert.length, csaf: main.csaf.length, c2: main.c2 ? main.c2.total : 0 }, csaf_at: main.csaf_at, abusech: { state: ab.state, key_ok: ab.state === "OK", http: ab.http || null, probe: "NO_PUBLIC_PROBE" } };
    return new Response(JSON.stringify(st), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "access-control-allow-origin": "*" } });
  }
  return onMain(ctx, env);
}
async function onMain(ctx, env) {
  const allowAbuse = env.ABUSECH_PUBLIC === "1" && Boolean(env.ABUSECH_AUTH_KEY);
  const mode = allowAbuse ? "allowed" : (env.ABUSECH_AUTH_KEY ? "blocked" : "unconfigured");
  const cache = caches.default, key = new Request("https://radar.wmm-hoa.com/api/cyberlive?v=6&mode=" + mode);
  const hit = await cache.match(key);
  if (hit) return hit;
  const [a, b, c, d, e, f] = await Promise.allSettled([rw(), kev(), certs(), c2(),
    cached("https://radar.wmm-hoa.com/_c/csaf?v=2", 3600, async () => ({ at: new Date().toISOString(), items: await csaf() })),
    allowAbuse ? cached("https://radar.wmm-hoa.com/_c/abusech?v=3", 3600, () => abusech(env)) : abusech(env)]);
  const ab = f.status === "fulfilled" ? f.value : { state: "UPSTREAM_ERROR" };
  const body = { at: new Date().toISOString(), rw: a.status === "fulfilled" ? a.value : [], kev: b.status === "fulfilled" ? b.value : [],
    cert: c.status === "fulfilled" ? c.value.items : [], c2: d.status === "fulfilled" ? d.value : null,
    csaf: e.status === "fulfilled" ? e.value.items : [], csaf_at: e.status === "fulfilled" ? e.value.at : null,
    abusech: ab.state === "OK" ? ab : { state: ab.state },
    ok: { rw: a.status === "fulfilled", kev: b.status === "fulfilled", cert: c.status === "fulfilled" ? c.value.ok : false, c2: d.status === "fulfilled", csaf: e.status === "fulfilled", abusech: ab.state },
    src: { rw: "https://www.ransomware.live/", kev: "https://www.cisa.gov/known-exploited-vulnerabilities-catalog", cert: CERTS.map(x => x[2]), c2: "https://feodotracker.abuse.ch/", csaf: "https://github.com/cisagov/CSAF" } };
  const res = new Response(JSON.stringify(body), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": `public, max-age=${TTL}`, "access-control-allow-origin": "*" } });
  if (body.ok.rw || body.ok.kev || body.c2 || body.cert.length || body.csaf.length) ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}
