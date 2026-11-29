// 체험 화면(/start/) 전환 집계 — 개인정보 없이 날짜·이벤트·언어별 건수만 센다(Cloudflare D1 GV_DB).
// POST {e, l}: 허용된 이벤트만 1 증가. GET: 최근 30일 합계(숫자만).
const EV = ["view", "pick", "match", "lock_view", "signup_click", "login_click", "m1_click", "fit_click"];
const j = (o, s) => new Response(JSON.stringify(o), { status: s || 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
async function ready(db) {
  await db.prepare("create table if not exists funnel (day text not null, ev text not null, lang text not null, n integer not null default 0, primary key (day, ev, lang))").run();
}
const kstDay = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
export async function onRequestPost({ request, env }) {
  if (!env.GV_DB) return j({ ok: false }, 503);
  let b = {};
  try { b = await request.json(); } catch (e) { return j({ ok: false }, 400); }
  const ev = String(b.e || ""), lang = b.l === "en" ? "en" : "ko";
  if (!EV.includes(ev)) return j({ ok: false }, 400);
  await ready(env.GV_DB);
  await env.GV_DB.prepare("insert into funnel (day, ev, lang, n) values (?, ?, ?, 1) on conflict(day, ev, lang) do update set n = n + 1").bind(kstDay(), ev, lang).run();
  return j({ ok: true });
}
export async function onRequestGet({ env }) {
  if (!env.GV_DB) return j({ ok: false }, 503);
  await ready(env.GV_DB);
  const since = new Date(Date.now() + 9 * 3600e3 - 30 * 864e5).toISOString().slice(0, 10);
  const r = await env.GV_DB.prepare("select day, ev, sum(n) n from funnel where day >= ? group by day, ev order by day").bind(since).all();
  const total = {};
  for (const x of r.results || []) total[x.ev] = (total[x.ev] || 0) + x.n;
  return j({ since, total, days: r.results || [] });
}
