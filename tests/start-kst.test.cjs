// 첫 화면의 날짜: 한국 시간 자정에 '오늘'이 바뀌고, 갱신 시각은 자료에 적힌 값 그대로 한국 시간으로만 옮긴다.
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
function at(file, now, updated, td) {
  const s = fs.readFileSync(path.join(__dirname, "..", file), "utf8"), a = s.indexOf("function kst("), b = s.indexOf("setInterval(function(){var n=kst("); assert.ok(a > 0 && b > a);
  const el = { "st-upd": {}, new: { textContent: "165" } }, R = Date; class D2 extends R { static now() { return R.parse(now); } }
  const c = vm.createContext({ Date: D2, D: updated ? { updated } : null, document: { getElementById: (i) => el[i], querySelector: () => el.new } });
  vm.runInContext(s.slice(a, b) + ";TD=" + JSON.stringify(td || null) + ";stamp()", c); return [el["st-upd"].textContent, String(el.new.textContent)];
}
const KO = "public/start/index.html", EN = "public/start/en/index.html", T25 = { date: "2026-12-25", n: { new: 24 } };
test("대표가 본 화면: 15:39 UTC 는 한국 12월 25일 00:39", () => { assert.deepEqual(at(KO, "2026-12-24T23:19:00Z", "2026-12-24T15:39Z", T25), ["오늘 12월 25일 · 자료 갱신 12월 25일 00:39 (한국 시간)", "24"]); assert.deepEqual(at(EN, "2026-12-24T23:19:00Z", "2026-12-24T15:39Z", T25), ["Today 25 Dec · Data updated 25 Dec 00:39 (Korea time)", "24"]); });
test("자정 1분 전과 정각", () => { assert.equal(at(KO, "2026-12-25T14:59:00Z", "2026-12-24T15:39Z", T25)[0], "오늘 12월 25일 · 자료 갱신 12월 25일 00:39 (한국 시간)"); assert.deepEqual(at(KO, "2026-12-25T15:00:00Z", "2026-12-24T15:39Z", T25), ["오늘 12월 26일 · 오늘 자료는 아직 없습니다. 마지막 갱신 12월 25일 00:39 (한국 시간)", "–"]); });
test("새 자료가 오면 다시 오늘 갱신", () => assert.deepEqual(at(KO, "2026-12-25T15:40:00Z", "2026-12-25T15:31Z", { date: "2026-12-26", n: { new: 0 } }), ["오늘 12월 26일 · 자료 갱신 12월 26일 00:31 (한국 시간)", "0"]));
test("해가 바뀌는 자정", () => assert.equal(at(KO, "2026-12-31T15:00:00Z", "2026-12-31T10:00Z")[0], "오늘 1월 1일 · 오늘 자료는 아직 없습니다. 마지막 갱신 12월 31일 19:00 (한국 시간)"));
test("시각을 읽을 수 없으면 지어내지 않는다", () => assert.deepEqual(at(KO, "2026-12-25T00:00:00Z", "어제"), [undefined, "–"]));
test("UTC 로 적은 자리가 남지 않는다", () => { for (const f of [KO, EN]) assert.ok(!/st-upd[^\n]*UTC/.test(fs.readFileSync(path.join(__dirname, "..", f), "utf8"))); });
