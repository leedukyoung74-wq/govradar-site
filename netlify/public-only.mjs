// 게시할 것만 dist 로 복사한다. 처음 보는 이름이 있으면 게시를 멈춘다(내부 파일이 새로 생겨 섞이는 것을 막는다).
import fs from "node:fs"; import path from "node:path";
export const PUBLIC = ["404.html", "_headers", "_redirects", "ar", "assets", "data", "embed.js", "embed", "en", "es", "favicon.ico", "feeds", "fr", "id", "index.html", "ko", "llms.txt", "robots.txt", "sitemap.xml", "vi", "widget"];
export const INTERNAL = ["README.md", "docs", "govradar_daily.py", "netlify", "netlify.toml", "ops", "quality", "review", "scripts", "tests", "node_modules", "dist"];
export const FORMS = ["consortium", "contract-request", "expert-apply", "feedback", "gcsme-member", "order", "partner-apply", "unlock"];
// 공개 폴더 안쪽까지 하나씩 본다. 종류·이름·내용 가운데 하나라도 걸리면 게시하지 않는다.
const KIND = new Set([".html", ".json", ".xml", ".webp", ".js", ".jpg", ".png", ".woff", ".txt", ".css", ".ico"]), BARE = new Set(["_headers", "_redirects"]);
const NAME = /(^|\/)\.|~$|(^|[\/._-])(backup|bak|old|orig|copy|draft|private|secret|internal|todo|test)([\/._-]|$)/i;
const TEXT = [["비밀값 꼴", /-----BEGIN [A-Z ]*PRIVATE KEY|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{30,}|\bsk-[A-Za-z0-9_-]{24,}|\bAIza[\w-]{30,}|\bAKIA[0-9A-Z]{16}\b/], ["휴대폰 번호", /(?<!\d)01[016789][ .-]?\d{3,4}[ .-]?\d{4}(?!\d)/], ["내부 표시", /내부 검토용|내부용|대외비|internal use only|not for public/i], ["컴퓨터 경로", /[A-Z]:\\{1,2}Users\\|\/home\/\w+\/|\/Users\/\w+\//]];
export function inspect(dir) {
  const bad = []; let files = 0;
  for (const e of fs.readdirSync(dir, { recursive: true, withFileTypes: true })) {
    const full = path.join(e.parentPath, e.name), rel = path.relative(dir, full).split(path.sep).join("/");
    if (e.isSymbolicLink()) { bad.push(rel + ": 바로가기"); continue; } if (NAME.test(rel)) bad.push(rel + ": 이름"); if (e.isDirectory()) continue;
    files++; const x = path.extname(e.name).toLowerCase(); if (!KIND.has(x) && !BARE.has(e.name)) { bad.push(rel + ": 종류"); continue; }
    if ([".webp", ".jpg", ".png", ".woff", ".ico"].includes(x)) continue; const t = fs.readFileSync(full, "utf8"); for (const [k, re] of TEXT) if (re.test(t)) bad.push(rel + ": " + k);
  }
  return { files, bad };
}

export function build(root, out) {
  const names = fs.readdirSync(root), odd = names.filter((n) => !PUBLIC.includes(n) && !INTERNAL.includes(n) && !n.startsWith("."));
  if (odd.length) throw new Error("공개인지 내부인지 정하지 않은 이름: " + odd.join(", "));
  const gone = PUBLIC.filter((n) => !names.includes(n)); if (gone.length) throw new Error("있어야 할 공개 파일이 없음: " + gone.join(", "));
  fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out); for (const n of PUBLIC) fs.cpSync(path.join(root, n), path.join(out, n), { recursive: true });
  const { files, bad } = inspect(out); if (bad.length) { fs.rmSync(out, { recursive: true, force: true }); throw new Error("공개하면 안 되는 것 " + bad.length + "개: " + bad.slice(0, 8).join(", ")); }
  const found = new Set();
  for (const f of fs.readdirSync(out, { recursive: true })) { if (f.endsWith(".html")) for (const m of fs.readFileSync(path.join(out, f), "utf8").matchAll(/<form\b[^>]*>/g)) if (/\bnetlify\b/.test(m[0]) && /netlify-honeypot="hp"/.test(m[0])) found.add(/\bname="([^"]+)"/.exec(m[0])?.[1]); }
  const lost = FORMS.filter((n) => !found.has(n)); if (lost.length) throw new Error("신청서 정의가 빠짐: " + lost.join(", "));
  return { files, forms: [...found].sort() };
}
if (process.argv[1] && import.meta.url.endsWith(path.basename(process.argv[1]))) { const r = build(process.cwd(), path.join(process.cwd(), "dist")); console.log("게시 파일 " + r.files + "개, 신청서 " + r.forms.length + "종: " + r.forms.join(", ")); }
