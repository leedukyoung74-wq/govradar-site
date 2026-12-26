/* The language part must survive pages it was not written for (independent review of e22d892, 2026-12-26). node --test tests/wmm-lang.test.cjs */
const test = require("node:test"), assert = require("node:assert"), W = require("../src/wmm-lang.js");
const D = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [W.key(k), v]));

/* a very small page: text nodes with a parent that answers closest/matches */
function page(texts, title, packs) {
  const nodes = texts.map(([text, cls]) => { const el = { closest: () => null, matches: (s) => cls === "tt" && s.startsWith(".tt > b"), textContent: text }; return { nodeType: 3, nodeValue: text, parentElement: el }; });
  const body = { nodeType: 1, querySelector: () => null, prepend() { } }, doc = { title, body, documentElement: { lang: "ko", classList: { toggle() { } } }, head: { append() { }, appendChild() { } }, addEventListener() { }, createElement: () => ({ appendChild() { }, addEventListener() { }, lastChild: {} }), createTextNode: () => ({}),
    createTreeWalker: () => { let i = 0; return { nextNode: () => nodes[i++] || null }; } };
  global.localStorage = { getItem: () => null, setItem() { } }; global.MutationObserver = class { observe() { } }; global.fetch = packs;
  W.start({ document: doc, location: { pathname: "/ko/x/", search: "" } }); return { doc, nodes };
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
