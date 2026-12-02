// 실시간 뉴스 제목 모음 (2026-11-23 대표 요청) — 구글 뉴스 RSS 검색 결과(제목·언론사·시각·링크)만, 15분 캐시
// GET /api/news?t=war|cyber|disaster|epidemic|prep&l=ko   또는   /api/news?c=VN&l=ko
import { NAMES } from "./_names.js";
const LANGS = ["ko", "en", "es", "fr", "ar", "vi", "id"];
const REGION_NAMES = {"PH-BARMM":"Bangsamoro Autonomous Region in Muslim Mindanao (BARMM)","IQ-KRI":"Kurdistan Region","TZ-ZAN":"Zanzibar","ID-AC":"Aceh","ID-PP":"Papua special autonomy provinces","PG-NSB":"Autonomous Region of Bougainville","MY-SBH":"Sabah","MY-SWK":"Sarawak","CN-HK":"Hong Kong SAR","CN-MO":"Macao SAR","DK-GL":"Greenland","DK-FO":"Faroe Islands","FI-AX":"Åland Islands","PT-20":"Azores","PT-30":"Madeira","ES-PV":"Basque Country","ES-CT":"Catalonia","GB-SCT":"Scotland","GB-WLS":"Wales","GB-NIR":"Northern Ireland","FR-NC":"New Caledonia","US-PR":"Puerto Rico","SO-SL":"Somaliland (de facto)"};
const countryName = (c,l) => Object.prototype.hasOwnProperty.call(NAMES,c) ? (NAMES[c][LANGS.indexOf(l)] || NAMES[c][1]) : Object.prototype.hasOwnProperty.call(REGION_NAMES,c) ? REGION_NAMES[c] : "";
const ED = { ko: "hl=ko&gl=KR&ceid=KR:ko", en: "hl=en-US&gl=US&ceid=US:en", es: "hl=es&gl=ES&ceid=ES:es", fr: "hl=fr&gl=FR&ceid=FR:fr", ar: "hl=ar&gl=AE&ceid=AE:ar", vi: "hl=vi&gl=VN&ceid=VN:vi", id: "hl=id&gl=ID&ceid=ID:id" };
const Q = {
  war: { ko: "전쟁 OR 공습 OR 휴전 OR 무력충돌", en: "war OR airstrike OR ceasefire OR \"armed conflict\"", es: "guerra OR bombardeo OR \"alto el fuego\"", fr: "guerre OR frappes OR \"cessez-le-feu\"", ar: "حرب OR غارة OR \"وقف إطلاق النار\"", vi: "chiến tranh OR không kích OR \"ngừng bắn\"", id: "perang OR serangan udara OR gencatan senjata" },
  cyber: { ko: "사이버 공격 OR 해킹 OR 랜섬웨어 OR \"개인정보 유출\"", en: "cyberattack OR ransomware OR \"data breach\" OR hackers", es: "ciberataque OR ransomware OR hackeo", fr: "cyberattaque OR rançongiciel OR piratage", ar: "هجوم سيبراني OR اختراق OR فدية", vi: "\"tấn công mạng\" OR ransomware OR \"tin tặc\"", id: "\"serangan siber\" OR ransomware OR peretasan" },
  disaster: { ko: "지진 OR 태풍 OR 홍수 OR 산불 OR 화산", en: "earthquake OR typhoon OR hurricane OR flood OR wildfire OR volcano", es: "terremoto OR huracán OR inundación OR incendio forestal", fr: "séisme OR typhon OR inondation OR incendie", ar: "زلزال OR إعصار OR فيضان", vi: "\"động đất\" OR bão OR lũ lụt", id: "gempa OR banjir OR topan OR kebakaran hutan" },
  epidemic: { ko: "감염병 OR 전염병 OR 집단감염 OR 질병관리청 OR WHO", en: "outbreak OR epidemic OR WHO OR virus cases", es: "brote OR epidemia OR OMS", fr: "épidémie OR OMS OR flambée", ar: "تفشي OR وباء OR منظمة الصحة العالمية", vi: "\"dịch bệnh\" OR \"bùng phát\" OR WHO", id: "wabah OR epidemi OR WHO" },
  prep: { ko: "비상 대비 권고 OR 비상용품 OR \"72시간\" OR 대피 요령 OR 민방위 OR 재난문자", en: "\"emergency kit\" OR \"emergency preparedness\" OR \"urges residents\" OR \"stockpile\"", es: "\"kit de emergencia\" OR \"72 horas\" OR \"recomienda a la población\"", fr: "\"kit d'urgence\" OR \"72 heures\" OR \"se préparer\" gouvernement", ar: "\"حقيبة الطوارئ\" OR \"72 ساعة\" OR الاستعداد", vi: "\"72 giờ\" OR \"chuẩn bị\" khẩn cấp chính phủ", id: "\"72 jam\" OR \"tas siaga\" OR siaga bencana pemerintah" },
};
const dec = s => s.replace(/<!\[CDATA\[|\]\]>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&#(\d+);/g, (m, n) => String.fromCharCode(+n)).replace(/&#x([0-9a-f]+);/gi, (m, n) => String.fromCharCode(parseInt(n, 16))).trim();
const J = (o, ttl) => new Response(JSON.stringify(o), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": `public, max-age=${ttl || 300}` } });
export async function onRequestGet(ctx) {
  const u = new URL(ctx.request.url), l = LANGS.includes(u.searchParams.get("l")) ? u.searchParams.get("l") : "en";
  const t = u.searchParams.get("t"), c = (u.searchParams.get("c") || "").toUpperCase();
  let q;
  const name = countryName(c,l);
  if (c && name) q = `"${name}" when:3d`;
  else if (!c && Object.prototype.hasOwnProperty.call(Q,t)) q = `(${Q[t][l] || Q[t].en}) when:2d`;
  else return J({ error: "bad topic" }, 60);
  const key = new Request(`https://radar.wmm-hoa.com/api/news?k=${encodeURIComponent(l + "|" + (c || t))}&v=3`), cache = caches.default;
  const hit = await cache.match(key); if (hit) return hit;
  let items = [], src = "Google News";
  const parse = (x, bing) => {
    const out = [], seen = new Set();
    for (const m of x.matchAll(/<item>([\s\S]*?)<\/item>/g)) {
      const it = m[1], g = k => { const mm = it.match(new RegExp(`<${k}[^>]*>([\\s\\S]*?)</${k}>`)); return mm ? dec(mm[1]) : ""; };
      const s = g(bing ? "News:Source" : "source"); let title = g("title"); if (s && title.endsWith(" - " + s)) title = title.slice(0, -(s.length + 3));
      let link = g("link"); if (bing) { try { link = new URL(link).searchParams.get("url") || link; } catch (e) {} }
      const k2 = title.slice(0, 40); if (!title || seen.has(k2)) continue; seen.add(k2);
      out.push({ t: title, s, u: link, d: Date.parse(g("pubDate")) || 0 });
    }
    return out;
  };
  const UA = { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "accept-language": l };
  try { const r = await fetch(`https://news.google.com/rss/search?q=${encodeURIComponent(q)}&${ED[l]}`, { headers: UA }); if (r.ok) items = parse(await r.text(), false); } catch (e) {}
  if (!items.length) {
    const MK = { ko: "ko-KR", en: "en-US", es: "es-ES", fr: "fr-FR", ar: "ar-XA", vi: "vi-VN", id: "id-ID" };
    const GW = { ko: ["정부", "경제", "정책"], en: ["government", "economy"], es: ["gobierno", "economía"], fr: ["gouvernement", "économie"], ar: ["حكومة", "اقتصاد"], vi: ["chính phủ", "kinh tế"], id: ["pemerintah", "ekonomi"] };
    const nm = name;
    const terms = c ? GW[l].map(w => nm + " " + w) : (Q[t][l] || Q[t].en).split(" OR ").map(x => x.replace(/[()"]/g, "").trim()).filter(Boolean).slice(0, 4);
    const res = await Promise.allSettled(terms.map(term => fetch(`https://www.bing.com/news/search?q=${encodeURIComponent(term)}&format=rss&setlang=${l}&mkt=${MK[l]}&qft=${encodeURIComponent('interval="8"')}`, { headers: UA }).then(r => r.ok ? r.text() : "")));
    const seen = new Set();
    for (const r of res) if (r.status === "fulfilled") for (const x of parse(r.value, true)) { const k = x.t.slice(0, 40); if (!seen.has(k)) { seen.add(k); items.push(x); } }
    src = "Bing News";
  }
  const cut = Date.now() - (c ? 7 : 3) * 864e5;
  if (c && name) {
    // 나라별 뉴스: 제목에 그 나라 이름이 있고, 연예·가십성 제목은 뺀다(사업·정책 판단에 쓰는 화면).
    const nm = name.toLowerCase();
    const SOFT = /미스 |모델|연예|며느리|결혼|열애|아이돌|드라마|celebrity|beauty queen|miss |model |romance|wedding|influencer|tiktok star|actress|actor /i;
    const strict = items.filter(x => x.t.toLowerCase().includes(nm) && !SOFT.test(x.t));
    if (strict.length >= 5) items = strict; else items = items.filter(x => !SOFT.test(x.t));
  }
  items = items.filter(x => { try { const u = new URL(x.u); return u.protocol === "https:" && !u.username && !u.password && (!u.port || u.port === "443") && Number.isFinite(x.d) && x.d > cut && x.d <= Date.now() + 300000; } catch { return false; } }).sort((a, b) => b.d - a.d).slice(0, 25);
  const res = J({ at: new Date().toISOString(), items, ok: items.length > 0, src, verification: "SEARCH_HEADLINES_NOT_FACT_CHECKED" }, items.length ? 900 : 120);
  if (items.length) ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}
