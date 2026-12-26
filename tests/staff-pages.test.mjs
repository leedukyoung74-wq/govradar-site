// 담당자 화면: 로그인 없이는 본문이 나가지 않는다. 바깥 연결 없음.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import path from "node:path"; import { execFileSync } from "node:child_process";
const { staff, isStaff } = await import("../functions/_staff.js"); const { review, quality } = await import("../functions/_staff_pages.js");
const T = "aaa.bbb.ccc", as = (u, status = 200) => async (url, o) => { assert.equal(new URL(url).pathname, "/.netlify/identity/user"); assert.equal(o.headers.authorization, "Bearer " + T); return new Response(JSON.stringify(u), { status }); };
const req = (p, o = {}) => ({ request: new Request("https://radar.wmm-hoa.com" + p, o) }), auth = { headers: { authorization: "Bearer " + T } };
const admin = { email: "x@example.com", confirmed_at: "2026-01-01", app_metadata: { roles: ["admin"] } };
test("로그인 없이는 본문 없음", async () => { for (const p of ["/review/", "/review", "/review/?a=1"]) { const r = await staff(review, as(admin))(req(p)), t = await r.text(); assert.equal(r.status, 401); assert.ok(!t.includes("사업기회 검수")); assert.match(r.headers.get("cache-control"), /no-store/); } });
test("담당자는 원문 그대로", async () => { for (const u of [admin, { email: "LeeDukYoung74@gmail.com", confirmed_at: "2026-01-01" }]) { const r = await staff(quality, as(u))(req("/quality/", auth)); assert.equal(r.status, 200); assert.equal(await r.text(), quality); assert.match(r.headers.get("cache-control"), /private, no-store/); } });
test("일반 회원·확인 안 된 이메일·장애는 거절", async () => {
  for (const g of [as({ ...admin, app_metadata: { roles: ["m5"] } }), as({ ...admin, confirmed_at: null }), as({ email: "leedukyoung74@gmail.com" }), as({ email: "leedukyoung74@gmail.com.evil.com", confirmed_at: "x" }), as({ email: "x@example.com", confirmed_at: "x", user_metadata: { roles: ["admin"] } }), as({ email: "x@example.com", confirmed_at: "x", app_metadata: { roles: "admin" } }), as(null), as(admin, 401), as(admin, 302), as(admin, 500), async () => { throw new Error("down"); }]) { const r = await staff(review, g)(req("/review/", auth)); assert.equal(r.status, 403); assert.ok(!(await r.text()).includes("사업기회 검수")); } });
test("이상한 표는 서버에 묻지도 않음", async () => { let asked = 0; for (const t of ["", "a.b", "a.b.c d", "../x", "a".repeat(9000) + ".b.c"]) assert.equal(await isStaff(t, async () => { asked++; return new Response("{}"); }), false); assert.equal(asked, 0); /* isStaff 가 오류를 삼켜도 물어본 횟수는 남는다 */
  await isStaff(T, async () => { asked++; return new Response("{}"); }); assert.equal(asked, 1); });
// 품질 화면의 집계를 실제 화면 스크립트로 돌려 본다(가짜 화면·가짜 자료)
async function runQuality(files) {
  const els = {}, el = id => els[id] ??= { textContent: "", innerHTML: "" }, src = quality.match(/<script>\n(\(async[\s\S]*?)<\/script>/)[1];
  const window = {}; new Function("globalThis", "module", fs.readFileSync(path.resolve(import.meta.dirname, "../public/assets/review-status.js"), "utf8").replace("typeof window !== 'undefined' ? window : globalThis", "globalThis"))(window, undefined);
  const fetch = async u => ({ ok: true, status: 200, json: async () => structuredClone(files[String(u).split("/").pop()]) });
  await new Function("window", "document", "fetch", "return " + src.trim().replace(/;$/, ""))(window, { getElementById: el, querySelector: el }, fetch); return els; }
test("품질 화면: 주소가 아닌 출처는 '원문 링크 없음'으로 센다", async () => {
  assert.match(quality, /<script src="\/assets\/review-status\.js"><\/script>\n<script>/);
  const e = await runQuality({ "countries.json": [{ iso: "KR" }], "regions.json": [], "opps.json": { items: [{ iso: "KR", source: "출처 미확인" }, { iso: "KR", source_url: "https://example.org/a" }, { iso: "KR", url: "javascript:alert(1)" }, { iso: "KR" }] } });
  const all = Object.values(e).map(x => x.innerHTML + x.textContent).join("|"); assert.match(all, /공식 원문 링크 없는 사업기회<\/th><td>3건/); assert.match(all, /읽기 완료/); });
test("품질 화면: 사업기회 목록이 없으면 0건이 아니라 형식 오류", async () => {
  for (const bad of [{}, { items: null }, null, { items: {} }]) { const e = await runQuality({ "countries.json": [], "regions.json": [], "opps.json": bad }); const all = Object.values(e).map(x => x.innerHTML + x.textContent).join("|"); assert.match(all, /자료 읽기 실패/, JSON.stringify(bad)); assert.ok(!/읽기 완료/.test(all)); }
  const ok = await runQuality({ "countries.json": [], "regions.json": [], "opps.json": { items: [] } }); assert.match(Object.values(ok).map(x => x.textContent).join("|"), /읽기 완료/); });
test("다른 방법과 아래 경로", async () => { assert.equal((await staff(review)(req("/review/", { method: "POST" }))).status, 405); assert.equal((await staff(review)(req("/review/index.html"))).status, 404); const h = await staff(review, as(admin))(req("/review/", { ...auth, method: "HEAD" })); assert.equal(await h.text(), ""); });
test("공개 폴더에 본문이 남아 있지 않고 모든 경로가 문을 지난다", () => {
  const root = path.resolve(import.meta.dirname, ".."); for (const k of ["review", "quality"]) { assert.ok(!fs.existsSync(path.join(root, "public", k))); const inc = JSON.parse(fs.readFileSync(path.join(root, "public/_routes.json"))).include; assert.ok(inc.includes("/" + k) && inc.includes("/" + k + "/*")); }
  for (const x of ["/.netlify/*", "/nfid/*", "/nfform", "/pay/*", "/mkey", "/api/req", "/api/news", "/api/cyberlive", "/api/hit", "/api/cfacts"]) assert.ok(JSON.parse(fs.readFileSync(path.join(root, "public/_routes.json"))).include.includes(x), x); });
test("시험 도구가 남긴 파일이 저장소에 없음", () => { for (const f of execFileSync("git", ["ls-files"], { cwd: path.resolve(import.meta.dirname, ".."), encoding: "utf8", maxBuffer: 1e8 }).split("\n")) assert.ok(!/^(\.wrangler|\.netlify|node_modules)\//.test(f), f); });
