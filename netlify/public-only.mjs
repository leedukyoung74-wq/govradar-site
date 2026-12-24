// 게시할 것만 dist 로 복사한다. 처음 보는 이름이 있으면 게시를 멈춘다(내부 파일이 새로 생겨 섞이는 것을 막는다).
import fs from "node:fs"; import path from "node:path";
export const PUBLIC = ["404.html", "_headers", "_redirects", "ar", "assets", "data", "embed.js", "embed", "en", "es", "favicon.ico", "feeds", "fr", "id", "index.html", "ko", "llms.txt", "robots.txt", "sitemap.xml", "vi", "widget"];
export const INTERNAL = ["README.md", "docs", "govradar_daily.py", "netlify", "netlify.toml", "ops", "quality", "review", "scripts", "tests", "node_modules", "dist"];
export const FORMS = ["consortium", "contract-request", "expert-apply", "feedback", "gcsme-member", "order", "partner-apply", "unlock"];
// 공개 폴더 안쪽까지 하나씩 본다. 종류·이름·내용 가운데 하나라도 걸리면 게시하지 않는다.
const KIND = new Set([".html", ".json", ".xml", ".webp", ".js", ".jpg", ".png", ".woff", ".txt", ".css", ".ico"]), BARE = new Set(["_headers", "_redirects"]);
const NAME = /(^|\/)\.|~$|(^|[\/._-])(backup|bak|old|orig|copy|draft|private|secret|internal|todo|test)([\/._-]|$)|\.(py|sh|bat|ps1|mjs|ts|sql|env|toml|yml|yaml|md|log|pem|key)\.[^\/]+$/i;
const TEXT = [["비밀값 꼴", /-----BEGIN [A-Z ]*PRIVATE KEY|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{30,}|\bsk-[A-Za-z0-9_-]{24,}|\bAIza[\w-]{30,}|\bAKIA[0-9A-Z]{16}\b/], ["휴대폰 번호", /(?<!\d)(?:01|\+?82[ .-]?\(?0?\)?1)[016789][ .-]?\d{3,4}[ .-]?\d{4}(?!\d)/], ["내부 표시", /내부 검토용|내부용|대외비|internal use only|not for public/i], ["컴퓨터 경로", /[A-Z]:\\{1,2}Users\\|\/home\/\w+\/|\/Users\/\w+\//]];
// 같은 글을 다르게 적은 것도 찾도록 풀어서 본다: UTF-16, \u 표기, &#x 표기, % 표기, 전각·풀어 쓴 글자, 보이지 않는 글자.
const MAGIC = { ".png": "89504e47", ".jpg": "ffd8ff", ".webp": "52494646", ".woff": "774f4646", ".ico": "00000100" };
const chr = (n) => { try { return String.fromCodePoint(n); } catch { return ""; } };
export function plain(b) {
  const t = b[0] === 0xff && b[1] === 0xfe ? b.toString("utf16le") : b[0] === 0xfe && b[1] === 0xff ? Buffer.from(b.subarray(0, b.length & ~1)).swap16().toString("utf16le") : b.toString("utf8");
  return t.replace(/\\u([0-9a-f]{4})/gi, (_, h) => chr(parseInt(h, 16))).replace(/&#x([0-9a-f]{1,6});/gi, (_, h) => chr(parseInt(h, 16))).replace(/&#(\d{1,7});/g, (_, n) => chr(+n)).replace(/(?:%[0-9a-f]{2})+/gi, (m) => { try { return decodeURIComponent(m); } catch { return m; } }).normalize("NFKC").replace(/[\u00ad\u200b-\u200f\u2060\ufeff]/g, "");
}
export function inspect(dir) {
  const bad = []; let files = 0;
  for (const e of fs.readdirSync(dir, { recursive: true, withFileTypes: true })) {
    const full = path.join(e.parentPath, e.name), rel = path.relative(dir, full).split(path.sep).join("/");
    if (e.isSymbolicLink()) { bad.push(rel + ": 바로가기"); continue; } if (NAME.test(rel)) bad.push(rel + ": 이름"); if (e.isDirectory()) continue;
    files++; const x = path.extname(e.name).toLowerCase(); if (!KIND.has(x) && !BARE.has(e.name)) { bad.push(rel + ": 종류"); continue; }
    const b = fs.readFileSync(full);
    if (MAGIC[x]) { if (!b.toString("hex", 0, 8).startsWith(MAGIC[x])) bad.push(rel + ": 그림·글꼴이 아님"); if (TEXT[0][1].test(b.toString("latin1"))) bad.push(rel + ": 비밀값 꼴"); if (x !== ".woff" && x !== ".ico" && b.includes("GPSL")) bad.push(rel + ": 사진 위치 정보"); continue; }
    const t = plain(b), raw = b.toString("utf8"); if (t.includes("\0")) bad.push(rel + ": 읽을 수 없는 글"); for (const [k, re] of TEXT) if (re.test(t) || re.test(raw)) bad.push(rel + ": " + k);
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
