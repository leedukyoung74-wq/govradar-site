// 첫 화면의 날짜와 숫자. 갱신 시각은 보는 사람이 있는 곳의 시간으로 옮기고, 한국 날짜로 센 '새 공고' 수는 어느 날의 수인지 밝힌다. 근거가 없으면 숫자를 숨긴다.
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { spawnSync } = require("node:child_process");
const run = `const fs=require("node:fs"),vm=require("node:vm");const [f,now,D,TD]=JSON.parse(process.argv[1]);const s=fs.readFileSync(f,"utf8"),a=s.indexOf("function kst("),b=s.indexOf("setInterval(function(){if(!D&&");if(a<0||b<a)throw 1;
const el={};for(const m of s.matchAll(/<b data-k="(\\w+)">([^<]*)<\\/b><span>([^<]*)<\\/span>/g))el[m[1]]={textContent:m[2],nextElementSibling:{textContent:m[3]}};const u={textContent:/id="st-upd"[^>]*>([^<]*)</.exec(s)[1]},R=Date;class D2 extends R{static now(){return R.parse(now)}}
const c=vm.createContext({Date:D2,Intl,D:D,document:{getElementById:i=>i==="st-upd"?u:null,querySelector:q=>el[/data-k="(\\w+)"/.exec(q)[1]]}});vm.runInContext(s.slice(a,b)+";TD="+JSON.stringify(TD)+(now==="처음"?"":";stamp()"),c);
console.log(JSON.stringify({upd:u.textContent,new:String(el.new.textContent),label:el.new.nextElementSibling.textContent,open:String(el.open.textContent),urg:String(el.urg.textContent),ctr:String(el.ctr.textContent)}))`;
const KO = "public/start/index.html", EN = "public/start/en/index.html";
const at = (tz, f, now, updated, td) => { const D = updated === null ? null : { updated, items: [{ d: "2026-12-20", i: "KR" }, { d: "2099-01-01", i: "KR" }, { d: "2099-01-02", i: "KR" }], ctrs: [["KR", 2]] };
  const r = spawnSync(process.execPath, ["-e", run, JSON.stringify([path.join(__dirname, "..", f), now, D, td || null])], { env: { ...process.env, TZ: tz }, encoding: "utf8" }); assert.equal(r.status, 0, r.stderr); return JSON.parse(r.stdout); };
const U = "2026-12-25T15:43Z", T = { updated: "2026-12-25T15:43Z", date: "2026-12-26", n: { new: 11, urgent: 145 } }, NOW = "2026-12-25T23:00:00Z";
const HIDDEN = { new: "–", open: "–", urg: "–", ctr: "–" }, nums = r => ({ new: r.new, open: r.open, urg: r.urg, ctr: r.ctr });
test("검수 재현 1: 뉴욕 25일 화면은 한국 26일에 센 11건을 '오늘'이라고 부르지 않는다", () => {
  assert.deepEqual(at("America/New_York", EN, NOW, U, T), { upd: "Today 25 Dec\nData updated 25 Dec 10:43 (your local time, GMT-5)\nCounts use the date in Korea, 26 Dec", new: "11", label: "New on 26 Dec (Korea)", open: "2", urg: "145", ctr: "1" });
  assert.equal(at("America/New_York", KO, NOW, U, T).label, "한국 12월 26일 새 공고"); });
test("보는 곳의 날짜가 한국 날짜와 같으면 '오늘 새로'", () => {
  assert.deepEqual([at("Asia/Seoul", KO, NOW, U, T).label, at("Asia/Seoul", KO, NOW, U, T).new], ["오늘 새로", "11"]);
  assert.equal(at("Asia/Kolkata", EN, NOW, U, T).label, "New today");
  assert.equal(at("UTC", EN, NOW, U, T).label, "New on 26 Dec (Korea)"); assert.equal(at("UTC", EN, "2026-12-26T00:00:00Z", U, T).label, "New today"); });
test("날짜변경선 양쪽: 키리바시(+14)와 호놀룰루(-10)", () => {
  assert.equal(at("Pacific/Kiritimati", EN, NOW, U, T).upd, "Today 26 Dec\nData updated 26 Dec 05:43 (your local time, GMT+14)\nCounts use the date in Korea, 26 Dec"); assert.equal(at("Pacific/Kiritimati", EN, NOW, U, T).label, "New today");
  const late = at("Pacific/Kiritimati", EN, "2026-12-26T11:00:00Z", U, T); assert.deepEqual([late.label, late.new], ["New on 26 Dec (Korea)", "11"]); assert.match(late.upd, /^Today 27 Dec\nNo update yet today/);
  assert.equal(at("Pacific/Honolulu", EN, NOW, U, T).label, "New on 26 Dec (Korea)"); });
test("검수 재현 2: 시각이 잘못됐거나 없으면 옛 날짜 대신 확인할 수 없다고 적고 숫자를 숨긴다", () => {
  for (const bad of ["invalid", "", undefined, 5, "2026-12-26", "2026-13-40T99:99Z", "2027-12-26T00:00Z"]) { const r = at("Asia/Seoul", KO, NOW, bad, null); assert.equal(r.upd, "오늘 12월 26일\n갱신 시각을 확인할 수 없습니다", String(bad)); assert.deepEqual(nums(r), HIDDEN); }
  const none = at("America/New_York", EN, NOW, null, null); assert.equal(none.upd, "Today 25 Dec\nUpdate time could not be confirmed"); assert.deepEqual(nums(none), HIDDEN); });
test("자료를 받기 전 화면에는 옛 날짜와 옛 숫자가 없다", () => { for (const f of [KO, EN]) { const s = fs.readFileSync(path.join(__dirname, "..", f), "utf8"); assert.doesNotMatch(s, /12월 1일<|1 Dec 2026/); assert.equal((s.match(/<b data-k="\w+">–<\/b>/g) || []).length, 4); } });
test("두 자료의 날짜가 다르거나 '새 공고' 자료만 잘못되면 그 수만 숨긴다", () => {
  for (const td of [null, { ...T, updated: "어제" }, { ...T, date: "2026-12-25" }, { ...T, date: "2026-12-27" }, { ...T, updated: "2026-12-24T15:43Z" }, { ...T, n: { new: "11", urgent: null } }]) { const r = at("Asia/Seoul", KO, NOW, U, td); assert.deepEqual([r.new, r.label, r.urg, r.open], ["–", "오늘 새로", "–", "2"], JSON.stringify(td)); } });
test("서울 자정 1분 전과 정각, 0건은 0", () => {
  assert.equal(at("Asia/Seoul", KO, "2026-12-26T14:59:00Z", U, T).new, "11"); const r = at("Asia/Seoul", KO, "2026-12-26T15:00:00Z", U, T); assert.equal(r.new, "–"); assert.equal(r.upd, "오늘 12월 27일\n오늘 자료는 아직 없습니다. 마지막 갱신 12월 26일 00:43 (한국 시간)\n숫자는 한국 날짜 12월 27일 기준");
  assert.equal(at("Asia/Seoul", KO, NOW, U, { ...T, n: { new: 0, urgent: 0 } }).new, "0"); });
test("해가 바뀌는 날과 서머타임 전후", () => {
  const Y = { updated: "2026-12-31T15:30Z", date: "2027-01-01", n: { new: 3, urgent: 1 } }; assert.equal(at("America/New_York", EN, "2026-12-31T20:00:00Z", "2026-12-31T15:30Z", Y).label, "New on 1 Jan (Korea)");
  assert.match(at("America/New_York", EN, "2027-03-14T06:59:00Z", "2027-03-14T06:30Z").upd, /14 Mar 01:30 \(your local time, GMT-5\)/); assert.match(at("America/New_York", EN, "2027-03-14T07:30:00Z", "2027-03-14T07:10Z").upd, /14 Mar 03:10 \(your local time, GMT-4\)/); });
test("시각이 잘못된 새 자료는 확인된 자료를 덮지 않는다", () => { for (const f of [KO, EN]) assert.match(fs.readFileSync(path.join(__dirname, "..", f), "utf8"), /if\(!tn\|\|!tn\.items\|\|!isFinite\(when\(tn\.updated\)\)\|\|when\(tn\.updated\)<=when\(D\.updated\)\)return;/); });
test("2차 검수 재현: 공고 목록과 하루 집계가 같은 수집이 아니면 섞지 않는다", () => {
  const old = at("Asia/Seoul", EN, NOW, "2026-12-24T15:43Z", T);
  assert.deepEqual(nums(old), { new: "–", urg: "–", open: "2", ctr: "1" }); assert.equal(old.upd, "Today 26 Dec\nNo update yet today. Last updated 25 Dec 00:43 (Korea time)\nCounts use the date in Korea, 26 Dec");
  for (const bad of ["invalid", "", null, undefined, "2027-12-26T00:00Z"]) assert.deepEqual(nums(at("Asia/Seoul", KO, NOW, bad === null ? "null" : bad, T)), HIDDEN, String(bad));
  // 실제 수집에서 집계는 목록보다 3~9분 늦다. 목록보다 먼저 만들어졌거나 30분 넘게 늦으면 다른 수집이다.
  const pair = (d, td) => at("Asia/Seoul", KO, "2026-12-26T05:00:00Z", d, { ...T, updated: td }).new;
  assert.deepEqual([pair("2026-12-25T15:39Z", "2026-12-25T15:43Z"), pair("2026-12-25T15:45Z", "2026-12-25T15:54Z"), pair("2026-12-25T15:39Z", "2026-12-25T16:09Z")], ["11", "11", "11"]);
  assert.deepEqual([pair("2026-12-25T15:43Z", "2026-12-25T15:39Z"), pair("2026-12-25T15:39Z", "2026-12-25T16:10Z"), pair("2026-12-25T15:39Z", "2026-12-26T01:00Z")], ["–", "–", "–"]);
  assert.equal(pair("2026-12-25T14:58Z", "2026-12-25T15:02Z"), "–", "수집 도중 한국 날짜가 바뀐 묶음은 어느 날의 수인지 알 수 없다"); });
test("숫자가 보일 때는 항상 어느 날짜 기준인지 함께 적는다", () => {
  for (const tz of ["Asia/Seoul", "America/New_York", "Pacific/Kiritimati", "UTC"]) { assert.match(at(tz, KO, NOW, U, T).upd, /숫자는 한국 날짜 12월 26일 기준$/); assert.match(at(tz, EN, NOW, U, T).upd, /Counts use the date in Korea, 26 Dec$/); } });
test("처음 자료를 받지 못하면 1분마다 다시 받는다", () => { for (const f of [KO, EN]) { const s = fs.readFileSync(path.join(__dirname, "..", f), "utf8"); assert.match(s, /if\(!D&&!document\.hidden&&Date\.now\(\)-\(load\.at\|\|0\)>55e3\)load\(\);/); assert.match(s, /if\(!d\|\|!d\.items\|\|!d\.ctrs\)throw 0;D=d;/); } });

// 아래 시험은 페이지 스크립트 전체를 가짜 시계·가짜 fetch 로 실제 실행한다. flow 는 자식 프로세스에서 돈다.
async function flow() {
  const fs = require("node:fs"), vm = require("node:vm");
  const [file, now, replies, steps] = JSON.parse(process.argv[1]);
  const html = fs.readFileSync(file, "utf8");
  let clock = Date.parse(now), seq = 0;
  class Fake extends Date { constructor(...a) { if (a.length) super(...a); else super(clock); } static now() { return clock; } }
  const node = () => ({ textContent: "", innerHTML: "", value: "", hidden: false, addEventListener() {}, querySelectorAll: () => [], scrollIntoView() {} });
  const ids = {}, stats = {}, calls = { data: 0, tenders: 0, today: 0, titles: 0 }, timers = new Map();
  const byId = i => ids[i] || (ids[i] = node());
  byId("out").hidden = true;
  for (const k of ["open", "new", "urg", "ctr"]) stats[k] = { textContent: "–", nextElementSibling: { textContent: "" } };
  const c = vm.createContext({ Date: Fake, Intl, Blob: class {}, navigator: { sendBeacon: () => true }, localStorage: { getItem: () => null, setItem() {} },
    document: { hidden: false, getElementById: byId, querySelector: q => stats[/data-k="(\w+)"/.exec(q)[1]], querySelectorAll: () => [] },
    setInterval: (fn, ms) => { timers.set(++seq, { fn, ms, next: clock + ms }); return seq; }, clearInterval: id => { timers.delete(id); },
    fetch: url => { const key = url === c.ST_DATA ? "data" : /(\w+)\.json$/.exec(url)[1]; calls[key]++;
      const r = replies[key].length > 1 ? replies[key].shift() : replies[key][0];
      return Promise.resolve({ ok: r !== 503, json: () => Promise.resolve(JSON.parse(JSON.stringify(r))) }); } });
  c.window = c;
  const flush = () => new Promise(done => setImmediate(done));
  for (const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(m[1], c);
  await flush();
  const shot = () => ({ open: String(stats.open.textContent), new: String(stats.new.textContent), urg: String(stats.urg.textContent), ctr: String(stats.ctr.textContent), calls: { ...calls } });
  const out = [shot()];
  for (const ms of steps) {
    const end = clock + ms;
    for (;;) {
      const t = [...timers.values()].filter(x => x.next <= end).sort((a, b) => a.next - b.next)[0];
      if (!t) break;
      clock = t.next; t.next += t.ms; t.fn(); await flush();
    }
    clock = end; out.push(shot());
  }
  console.log(JSON.stringify(out));
}
const play = (f, now, replies, steps) => { const r = spawnSync(process.execPath, ["-e", `(${flow})()`, JSON.stringify([path.join(__dirname, "..", f), now, replies, steps])], { env: { ...process.env, TZ: "Asia/Seoul" }, encoding: "utf8" }); assert.equal(r.status, 0, r.stderr); return JSON.parse(r.stdout); };
const item = (i, d) => ({ i, d, x: [], t: i + d, u: "https://example.org/" + i + d });
const list = (updated, items) => ({ updated, items, cn: { KR: "KR", US: "US" }, ctrs: [["KR", 1], ["US", 1]], sec: [] });
const GOOD = list(U, [item("KR", "2026-12-26"), item("US", "2026-12-27")]);
const feed = (updated, deadlines) => ({ updated, items: deadlines.map((d, n) => ({ iso: "KR", deadline: d, url: "https://example.org/" + n })) });
const replies = over => ({ data: [GOOD], tenders: [feed(U, ["2026-12-27"])], today: [T], titles: [{ items: {} }], ...over });
const view = s => [s.open, s.new, s.urg, s.ctr];

test("실행: 한국 자정이 지나면 마감된 공고의 나라도 나라 수에서 빠진다", () => { for (const f of [KO, EN]) {
  const [a, b] = play(f, "2026-12-26T14:59:00Z", replies(), [90e3]);
  assert.deepEqual([a.open, a.ctr, b.open, b.ctr], ["2", "2", "1", "1"]); } });
test("실행: 처음 받기가 실패하거나 자료 구조가 잘못되면 1분 뒤 다시 받아 복구한다", () => {
  const bad = [503, { updated: U, items: {}, ctrs: [] }, { ...GOOD, items: [null] }, { ...GOOD, sec: undefined }, { ...GOOD, cn: undefined }, { ...GOOD, ctrs: {} }];
  for (const f of [KO, EN]) for (const first of bad) {
    const [a, b] = play(f, NOW, replies({ data: [first, GOOD] }), [61e3]);
    assert.deepEqual(view(a), ["–", "–", "–", "–"], JSON.stringify(first));
    assert.deepEqual([view(b), b.calls.data], [["2", "11", "145", "2"], 2], JSON.stringify(first)); } });
test("실행: 목록이 오늘 자료여도 집계가 실패하면 5분 간격으로 다시 받고, 받은 뒤에는 멈춘다", () => {
  for (const f of [KO, EN]) for (const first of [503, { ...T, n: { new: "11", urgent: null } }]) {
    const [a, b, c, d] = play(f, NOW, replies({ today: [first, T] }), [240e3, 100e3, 900e3]);
    assert.deepEqual([a.new, b.calls.today, c.calls.today, c.new, c.urg, d.calls.today], ["–", 1, 2, "11", "145", 2], JSON.stringify(first)); } });
test("실행: 시각이 잘못되었거나 오래된 새 목록은 버리고, 더 새로운 목록은 반영한다", () => { for (const f of [KO, EN]) {
  for (const updated of ["invalid", "2027-12-26T00:00Z", "2026-12-24T15:43Z"]) assert.equal(play(f, NOW, replies({ tenders: [feed(updated, ["2026-12-27"])] }), [])[0].open, "2", updated);
  assert.equal(play(f, NOW, replies({ tenders: [feed("2026-12-25T15:50Z", ["2026-12-27", "2026-12-28", "2026-12-29"])] }), [])[0].open, "3"); } });
