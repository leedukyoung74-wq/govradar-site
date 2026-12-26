/* The language part must survive pages it was not written for (independent review of e22d892, 2026-12-26). node --test tests/wmm-lang.test.cjs */
const test = require("node:test"), assert = require("node:assert"), W = require("../src/wmm-lang.js");
const D = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [W.key(k), v]));

/* a very small page: text nodes with a parent that answers closest/matches */
function page(texts, title, packs, stored) {
  const made = [];
  const nodes = texts.map(([text, cls]) => { const el = { closest: () => null, matches: (s) => cls === "tt" && s.startsWith(".tt > b"), textContent: text }; return { nodeType: 3, nodeValue: text, parentElement: el }; });
  const body = { nodeType: 1, querySelector: () => null, prepend() { } }, doc = { title, body, documentElement: { lang: "ko", classList: { toggle() { } } }, head: { append() { }, appendChild() { } }, addEventListener() { }, createElement: () => { const el = { appendChild() { }, addEventListener(t, f) { el.press = f; }, lastChild: {} }; made.push(el); return el; }, createTextNode: () => ({}),
    createTreeWalker: () => { let i = 0; return { nextNode: () => nodes[i++] || null }; } };
  global.localStorage = { getItem: () => stored || null, setItem() { } }; global.MutationObserver = class { observe() { } }; global.fetch = packs;
  W.start({ document: doc, location: { pathname: "/ko/x/", search: "" } }); return { doc, nodes, press: () => made.filter((e) => e.press).forEach((e) => e.press()) };
}
const pack = (m, ms) => () => new Promise((ok) => setTimeout(() => ok({ ok: true, json: () => Promise.resolve({ m }) }), ms)), wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

test("an empty or odd tab title does not stop the page", async () => {
  for (const t of ["", "a\nb", undefined]) assert.equal(W.title(t, "ko", {}), null);
  const p = page([["Contact us"]], "", pack(D({ "Contact us": "문의하기" }), 1)); await wait(40); assert.equal(p.nodes[0].nodeValue, "문의하기");
});
test("a heading outside any list does not stop what follows", async () => {
  const p = page([["Supply of equipment", "tt"], ["Contact us"]], "T", pack(D({ "Contact us": "문의하기" }), 1)); await wait(40); assert.equal(p.nodes[1].nodeValue, "문의하기"); assert.match(p.nodes[0].nodeValue, /번역 준비 중/);
});
test("a translation that arrives late is still used, also for plain text and the tab title", async () => {
  const p = page([["Contact us"]], "World map", pack(D({ "Contact us": "문의하기", "World map": "세계 지도" }), 2700)); await wait(2600); assert.equal(p.nodes[0].nodeValue, "Contact us"); await wait(300); assert.equal(p.nodes[0].nodeValue, "문의하기"); assert.equal(p.doc.title, "세계 지도");
});

test("the tab title follows the original/translation switch and is never lost", async () => {
  const d = D({ "World map": "세계 지도", "Supply of medical equipment": "의료 장비 공급" });
  let p = page([["Supply of medical equipment", "tt"]], "World map", pack(d, 10), "1"); await wait(60); assert.equal(p.doc.title, "World map"); assert.equal(p.nodes[0].nodeValue, "Supply of medical equipment");      // 원문 보기로 들어온 사람
  p.press(); assert.equal(p.doc.title, "세계 지도"); assert.equal(p.nodes[0].nodeValue, "의료 장비 공급"); p.press(); assert.equal(p.doc.title, "World map");
  p = page([["Supply of medical equipment", "tt"]], "World map", pack(d, 10)); await wait(60); assert.equal(p.doc.title, "세계 지도"); p.press(); assert.equal(p.doc.title, "World map"); p.press(); assert.equal(p.doc.title, "세계 지도");
});
test("the page's own translation wins over the common one, whichever arrives first", async () => {
  for (const [common, own] of [[10, 80], [80, 10]]) {
    const fetch = (u) => new Promise((ok) => setTimeout(() => ok({ ok: true, json: () => Promise.resolve({ m: D({ "World map": /_common/.test(u) ? "공통 제목" : "페이지 제목", "Contact us": /_common/.test(u) ? "문의하기" : undefined }) }) }), /_common/.test(u) ? common : own));
    const p = page([["Contact us"]], "World map", fetch); await wait(160); assert.equal(p.doc.title, "페이지 제목", common + "/" + own); assert.equal(p.nodes[0].nodeValue, "문의하기");
  }
});
