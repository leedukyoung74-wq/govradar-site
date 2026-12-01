// 사이버 공격 실시간 소식 (2026-11-22 대표 요청) — 10분마다 원 출처에서 새로 받아 캐시
//  1) ransomware.live: 랜섬웨어 조직이 유출 사이트에 올린 피해 주장 (사실 확인 전). 피해 기관 이름·유출 링크·본문은 싣지 않고 나라·업종·조직·날짜만.
//  2) 미국 CISA KEV: 실제 공격에 쓰인 것이 확인된 취약점 (최근 추가분)
//  3) 각국 침해대응센터(CERT) 공식 경보 — 한국 KISA 보안공지·일본 JPCERT 주의환기·프랑스 CERT-FR·영국 NCSC (2026-12-01, 무료 공개 RSS)
//  4) abuse.ch Feodo Tracker — 봇넷 지휘서버(C2) 공개 차단 목록, 나라·악성코드·상태만 (IP 주소는 싣지 않음)
import { CENT } from "./_cent.js";
const TTL = 600;
const J = (o, s) => new Response(JSON.stringify(o), { status: s || 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=300", "access-control-allow-origin": "*" } });
async function rw() {
  const r = await fetch("https://api.ransomware.live/v2/recentvictims", { headers: { "user-agent": "GOV-RADAR/1.0 (+https://radar.wmm-hoa.com)", accept: "application/json" } });
  if (!r.ok) throw new Error("rw " + r.status);
  const a = await r.json(), since = Date.now() - 7 * 864e5, out = [];
  for (const v of Array.isArray(a) ? a : []) {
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
  return (j.vulnerabilities || []).sort((a, b) => (b.dateAdded || "").localeCompare(a.dateAdded || "")).slice(0, 15)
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
  for (const x of Array.isArray(a) ? a : []) {
    const c = String(x.country || "").toUpperCase().slice(0, 2) || "??", k = c + "|" + String(x.malware || "").slice(0, 30);
    const q = by[k] || (by[k] = { c, m: String(x.malware || "").slice(0, 30), n: 0, on: 0, last: "" });
    q.n++; if (x.status === "online") q.on++; if (String(x.last_online || "") > q.last) q.last = String(x.last_online || "").slice(0, 10);
  }
  const list = Object.values(by).sort((p, q) => q.on - p.on || q.n - p.n);
  return { total: (a || []).length, online: list.reduce((s, q) => s + q.on, 0), list: list.slice(0, 12) };
}
export async function onRequestGet(ctx) {
  const cache = caches.default, key = new Request("https://radar.wmm-hoa.com/api/cyberlive?v=2");
  const hit = await cache.match(key);
  if (hit) return hit;
  const [a, b, c, d] = await Promise.allSettled([rw(), kev(), certs(), c2()]);
  const body = { at: new Date().toISOString(), rw: a.status === "fulfilled" ? a.value : [], kev: b.status === "fulfilled" ? b.value : [],
    cert: c.status === "fulfilled" ? c.value.items : [], c2: d.status === "fulfilled" ? d.value : null,
    ok: { rw: a.status === "fulfilled", kev: b.status === "fulfilled", cert: c.status === "fulfilled" ? c.value.ok : false, c2: d.status === "fulfilled" },
    src: { rw: "https://www.ransomware.live/", kev: "https://www.cisa.gov/known-exploited-vulnerabilities-catalog", cert: CERTS.map(x => x[2]), c2: "https://feodotracker.abuse.ch/" } };
  const res = new Response(JSON.stringify(body), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": `public, max-age=${TTL}`, "access-control-allow-origin": "*" } });
  if (body.ok.rw || body.ok.kev || body.c2 || body.cert.length) ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}
