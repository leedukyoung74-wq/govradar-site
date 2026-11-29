// 나라 기본 지표 무료 자동 확인 — Wikidata(국가원수·정부수반) + World Bank(성장률·물가·GDP).
// GET /api/cfacts?iso=VN&l=ko → 하루 한 번 새로 받아 Cloudflare 캐시에 둔다(AI·크레딧 사용 없음).
const LANGS = ["ko", "en", "es", "fr", "ar", "vi", "id"];
const UA = { "User-Agent": "GOV-RADAR/1.0 (https://radar.wmm-hoa.com; free public data)" };
const j = (o, s, age) => new Response(JSON.stringify(o), { status: s || 200, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=" + (age || 3600) } });

async function wikidata(iso, L) {
  const q = `SELECT ?iso3 ?hos ?hosLabel ?hog ?hogLabel WHERE { ?c wdt:P297 "${iso}"; wdt:P298 ?iso3. OPTIONAL{?c p:P35 ?s1. ?s1 ps:P35 ?hos. FILTER NOT EXISTS{?s1 pq:P582 ?e1}} OPTIONAL{?c p:P6 ?s2. ?s2 ps:P6 ?hog. FILTER NOT EXISTS{?s2 pq:P582 ?e2}} SERVICE wikibase:label { bd:serviceParam wikibase:language "${L},en". } } LIMIT 6`;
  const r = await fetch("https://query.wikidata.org/sparql?format=json&query=" + encodeURIComponent(q), { headers: { ...UA, accept: "application/sparql-results+json" } });
  if (!r.ok) return null;
  const b = (await r.json()).results.bindings;
  if (!b.length) return null;
  const uniq = (k) => [...new Set(b.map((x) => x[k + "Label"] && x[k + "Label"].value).filter((v) => v && !/^Q\d+$/.test(v)))];
  return { iso3: b[0].iso3 && b[0].iso3.value, hos: uniq("hos"), hog: uniq("hog") };
}

async function worldbank(iso) {
  const ind = ["NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG", "NY.GDP.MKTP.CD", "SP.POP.TOTL"];
  const out = {};
  await Promise.all(ind.map(async (k) => {
    try {
      const r = await fetch(`https://api.worldbank.org/v2/country/${iso}/indicator/${k}?format=json&mrnev=1`, { headers: UA });
      const d = await r.json();
      const x = d && d[1] && d[1][0];
      if (x && x.value != null) out[k] = { year: x.date, value: x.value };
    } catch (e) {}
  }));
  return out;
}

export async function onRequestGet({ request, waitUntil }) {
  const u = new URL(request.url);
  const iso = String(u.searchParams.get("iso") || "").toUpperCase();
  const L = LANGS.includes(u.searchParams.get("l")) ? u.searchParams.get("l") : "en";
  if (!/^[A-Z]{2}$/.test(iso)) return j({ error: "iso" }, 400);
  const key = new Request(`https://radar.wmm-hoa.com/api/cfacts?iso=${iso}&l=${L}&v=1`);
  const cache = caches.default;
  const hit = await cache.match(key);
  if (hit) return hit;
  const [wd, wb] = await Promise.all([wikidata(iso, L).catch(() => null), worldbank(iso).catch(() => ({}))]);
  const body = {
    iso, checked: new Date().toISOString(),
    leaders: wd ? { head_of_state: wd.hos, head_of_government: wd.hog } : null,
    growth: wb["NY.GDP.MKTP.KD.ZG"] || null, inflation: wb["FP.CPI.TOTL.ZG"] || null,
    gdp_usd: wb["NY.GDP.MKTP.CD"] || null, population: wb["SP.POP.TOTL"] || null,
    sources: [{ t: "Wikidata", u: "https://www.wikidata.org/" }, { t: "World Bank Open Data", u: `https://data.worldbank.org/country/${iso}` }],
  };
  const res = j(body, 200, 86400);
  if (wd || Object.keys(wb).length) waitUntil(cache.put(key, res.clone()));
  return res;
}
