// 첫 화면의 날짜: 보는 사람이 있는 곳의 자정에 '오늘'이 바뀌고, 갱신 시각은 자료에 적힌 값을 그곳 시간으로만 옮긴다.
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { spawnSync } = require("node:child_process");
const run = `const fs=require("node:fs"),vm=require("node:vm");const [f,now,updated,td]=JSON.parse(process.argv[1]);const s=fs.readFileSync(f,"utf8"),a=s.indexOf("function kst("),b=s.indexOf("setInterval(function(){var n=kst(");if(a<0||b<a)throw 1;
const el={"st-upd":{},n:{textContent:"165"}},R=Date;class D2 extends R{static now(){return R.parse(now)}}
vm.runInContext(s.slice(a,b)+";TD="+JSON.stringify(td||null)+";stamp()",vm.createContext({Date:D2,Intl,D:updated?{updated}:null,document:{getElementById:i=>el[i],querySelector:()=>el.n}}));console.log(JSON.stringify([el["st-upd"].textContent??null,String(el.n.textContent)]))`;
const at = (tz, f, ...a) => { const r = spawnSync(process.execPath, ["-e", run, JSON.stringify([path.join(__dirname, "..", f), ...a])], { env: { ...process.env, TZ: tz }, encoding: "utf8" }); assert.equal(r.status, 0, r.stderr); return JSON.parse(r.stdout); };
const KO = "public/start/index.html", EN = "public/start/en/index.html", U = "2026-12-24T15:39Z", T = { updated: "2026-12-24T15:42Z", date: "2026-12-25", n: { new: 24 } }, NOW = "2026-12-24T23:19:00Z";
test("같은 순간을 나라마다 그곳 날짜로", () => {
  assert.deepEqual(at("Asia/Seoul", KO, NOW, U, T), ["오늘 12월 25일\n자료 갱신 12월 25일 00:39 (한국 시간)", "24"]);
  assert.deepEqual(at("America/New_York", EN, NOW, U, T), ["Today 24 Dec\nData updated 24 Dec 10:39 (your local time, GMT-5)", "24"]);
  assert.deepEqual(at("Europe/London", EN, NOW, U, T), ["Today 24 Dec\nData updated 24 Dec 15:39 (your local time, GMT+0)", "24"]);
  assert.deepEqual(at("Asia/Kolkata", KO, NOW, U, T), ["오늘 12월 25일\n오늘 자료는 아직 없습니다. 마지막 갱신 12월 24일 21:09 (현지 시간, GMT+5:30)", "–"]); });
test("서울의 자정 1분 전과 정각", () => { assert.match(at("Asia/Seoul", KO, "2026-12-25T14:59:00Z", U, T)[0], /^오늘 12월 25일\n자료 갱신/); assert.deepEqual(at("Asia/Seoul", KO, "2026-12-25T15:00:00Z", U, T), ["오늘 12월 26일\n오늘 자료는 아직 없습니다. 마지막 갱신 12월 25일 00:39 (한국 시간)", "–"]); });
test("새 자료가 오면 다시 오늘 갱신, 0건은 0 으로", () => assert.deepEqual(at("Asia/Seoul", KO, "2026-12-25T15:40:00Z", "2026-12-25T15:31Z", { updated: "2026-12-25T15:33Z", n: { new: 0 } }), ["오늘 12월 26일\n자료 갱신 12월 26일 00:31 (한국 시간)", "0"]));
test("해가 바뀌는 자정", () => assert.match(at("Asia/Seoul", KO, "2026-12-31T15:00:00Z", "2026-12-31T10:00Z")[0], /^오늘 1월 1일\n.*12월 31일 19:00/));
test("서머타임이 있는 곳은 그때의 시차로", () => assert.equal(at("America/New_York", EN, "2027-07-01T12:00:00Z", "2027-07-01T04:30Z")[0], "Today 1 Jul\nData updated 1 Jul 00:30 (your local time, GMT-4)"));
test("시각을 읽을 수 없으면 지어내지 않는다", () => assert.deepEqual(at("Asia/Seoul", KO, NOW, "어제"), [null, "–"]));
