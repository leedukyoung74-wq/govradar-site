/* 한 언어 표시 부품과 연결 상태. 접속 없음. node --test tests/one-language.test.cjs */
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const W = require("../public/assets/wmm-lang.js"), PUB = path.join(__dirname, "../public"), LANGS = ["ko", "en", "es", "fr", "ar", "vi", "id"];
const D = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [W.key(k), v]));

test("every language has every label and none is left in another script", () => {
  const keys = Object.keys(W.T.ko).sort();
  for (const l of LANGS) { assert.deepEqual(Object.keys(W.T[l]).sort(), keys, l); for (const v of Object.values(W.T[l])) assert.equal(/[\uac00-\ud7a3]/.test(v), l === "ko", l + v); }
  for (const v of Object.values(W.T.ar)) assert.match(v, /[\u0600-\u06ff]/);
});
test("text already in the chosen language is left alone", () => {
  for (const [t, l] of [["케냐 도로 공사", "ko"], ["Road works in Kenya", "en"], ["Suministro de equipos para la red", "es"], ["Fourniture et installation des pompes", "fr"], ["توريد معدات", "ar"], ["Cung cấp thiết bị cho dự án", "vi"], ["Pengadaan peralatan untuk proyek", "id"]]) assert.equal(W.render(t, l, {}, "t"), null, t);
});
test("a title without a translation becomes a plain label, never an invented title", () => {
  assert.equal(W.render("Travaux de construction de 12 forages", "ko", {}, "").x, "공사 입찰 공고 · 제목 번역 준비 중");
  assert.equal(W.render("Електрична енергія", "ko", {}, "GO").x, "물품 구매 공고 · 제목 번역 준비 중");
  assert.equal(W.render("Al Jazeera — Iran says two tankers catch fire (2026-10-18)", "ko", {}, "w").x, "Al Jazeera 기사·자료 (2026-10-18) · 제목 번역 준비 중");
  assert.equal(W.render("케냐 도로 공사 입찰", "fr", {}, "").how, "wait");
});
test("a translation wins, also inside joined text", () => {
  const d = D({ "Road works": "도로 공사", "Water Supply": "상수도", "Other Water Supply, Sanitation and Waste Management": "기타 상하수도·폐기물 관리", "Budget out": "예산 공개" });
  assert.equal(W.render("Road works", "ko", d, "").x, "도로 공사"); assert.equal(W.render("The Star - Budget out", "ko", d, "w").x, "The Star - 예산 공개");
  assert.equal(W.render("US$8M · Water Supply, Other Water Supply, Sanitation and Waste Management", "ko", d, null).x, "US$8M · 상수도, 기타 상하수도·폐기물 관리");
  assert.equal(W.render("2026-12-16 · PARATUS LTD (Kenya) · US$30k", "ko", {}, null).x, "2026-12-16 · PARATUS LTD (케냐) · US$30k");
});
test("names, codes and unknown plain text are not touched", () => {
  for (const t of ["WORLD MAKING MEMBERS", "SDGT · GLOMAG", "PARATUS TELECOMMUNICATION LTD", "1 USD = 130.2 KES"]) assert.equal(W.render(t, "ko", {}, null), null, t);
});
test("the language comes from the address first", () => {
  const doc = { documentElement: { lang: "ko" } };
  assert.equal(W.pick({ pathname: "/signals/es/" }, doc), "es"); assert.equal(W.pick({ pathname: "/hazards/", search: "?l=fr" }, doc), "fr"); assert.equal(W.pick({ pathname: "/hazards/" }, doc), "ko"); assert.equal(W.pack("/ko/kenya/guide/"), "kenya_guide");
});
test("text that differs only in its numbers uses one frame", () => {
  const d = D({ "closes # · time not given": "마감 # · 시각 없음", "verification delayed": "확인 지연" });
  assert.equal(W.render("closes 2027-01-08 · time not given", "ko", d, null).x, "마감 2027-01-08 · 시각 없음");
  assert.equal(W.render("closes soon · time not given", "ko", d, null), null); assert.equal(W.render("closes # · time not given 3", "ko", d, null), null);
});
test("the browser tab title follows the chosen language", () => {
  const d = D({ "World map": "Mapa del mundo" });
  assert.equal(W.title("GOV RADAR \u00b7 World map", "es", d), "GOV RADAR \u00b7 Mapa del mundo"); assert.equal(W.title("Greece government projects, tenders and ODA | GOV RADAR", "id", {}), "Yunani: proyek pemerintah, tender, dan ODA | GOV RADAR");
  assert.equal(W.title("How to sell to the Government of Kenya \u00b7 GOV RADAR", "ko", {}), "케냐 정부에 파는 법 \u00b7 GOV RADAR");
  for (const t of ["GOV RADAR", "Nowhere land government projects, tenders and ODA | GOV RADAR", "Argelia: proyectos | GOV RADAR"]) assert.equal(W.title(t, "es", d), null, t);
  assert.equal(W.title("Greece government projects, tenders and ODA | GOV RADAR", "en", {}), null);
});
test("no page sends the visitor to another language", () => {
  for (const l of LANGS) (function walk(d) {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const f = path.join(d, e.name); if (e.isDirectory()) { walk(f); continue; } if (e.name !== "index.html") continue;
      const s = fs.readFileSync(f, "utf8"), to = /location\.replace\("\/(\w\w)\//.exec(s); assert.ok(!to || to[1] === l || !LANGS.includes(to[1]), f);
      assert.equal((/<html[^>]*lang="(\w\w)/.exec(s) || [])[1], l, f);
    }
  })(path.join(PUB, l));
});
test("every public page is wired once and no link drops the chosen language", () => {
  let n = 0; const skip = /^(playground|owner|review|quality|data|pay|widget)\//;
  (function walk(d) {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const f = path.join(d, e.name), rel = path.relative(PUB, f).split(path.sep).join("/");
      if (e.isDirectory()) { walk(f); continue; }
      if (!rel.endsWith(".html") || skip.test(rel) || rel === "404.html") continue;
      const s = fs.readFileSync(f, "utf8"); if (!/<html|<!doctype/i.test(s)) continue;
      assert.equal(s.split("/assets/wmm-lang.js").length - 1, 1, rel); n++;
      const l = rel.split("/")[0]; if (!LANGS.includes(l) || l === "en") continue;
      assert.ok(!/href="\/(hazards|support)\/\?(l|lang)=en"/.test(s), rel);
    }
  })(PUB);
  assert.ok(n > 1800, String(n));
});
