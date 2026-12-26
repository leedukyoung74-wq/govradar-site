// 게시할 것만 dist 로 복사한다. 처음 보는 이름이 있으면 게시를 멈춘다(내부 파일이 새로 생겨 섞이는 것을 막는다).
import fs from "node:fs"; import path from "node:path"; import zlib from "node:zlib";
export const PUBLIC = ["404.html", "_headers", "_redirects", "ar", "assets", "data", "embed.js", "embed", "en", "es", "favicon.ico", "feeds", "fr", "id", "index.html", "ko", "llms.txt", "robots.txt", "sitemap.xml", "vi", "widget"];
export const INTERNAL = ["README.md", "docs", "govradar_daily.py", "netlify", "netlify.toml", "ops", "quality", "review", "scripts", "tests", "node_modules", "dist"];
export const FORMS = ["consortium", "contract-request", "expert-apply", "feedback", "gcsme-member", "order", "partner-apply", "unlock"];
// 공개 폴더 안쪽까지 하나씩 본다. 종류·이름·내용 가운데 하나라도 걸리면 게시하지 않는다.
const KIND = new Set([".html", ".json", ".xml", ".webp", ".js", ".jpg", ".png", ".woff", ".txt", ".css", ".ico"]), BARE = new Set(["_headers", "_redirects"]);
const NAME = /(^|\/)\.|~$|(^|[\/._-])(backup|bak|old|orig|copy|draft|private|secret|internal|todo|test)([\/._-]|$)|\.(py|sh|bat|ps1|mjs|ts|sql|env|toml|yml|yaml|md|log|pem|key)\.[^\/]+$/i;
const TEXT = [["비밀값 꼴", /-----BEGIN [A-Z ]*PRIVATE KEY|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{30,}|\bsk-[A-Za-z0-9_-]{24,}|\bAIza[\w-]{30,}|\bAKIA[0-9A-Z]{16}\b/], ["휴대폰 번호", /(?<!\d)(?:01|\+?82[ .-]{0,2}\(?0?\)?1)[016789][ .-]{0,2}\d{3,4}[ .-]{0,2}\d{4}(?!\d)/], ["내부 표시", /내부 검토용|내부용|대외비|internal use only|not for public/i], ["컴퓨터 경로", /[A-Z]:\\{1,2}Users\\|\/home\/\w+\/|\/Users\/\w+\//]];
// 같은 글을 다르게 적은 것도 찾도록 풀어서 본다: UTF-16, \u 표기, &#x 표기, % 표기, 전각·풀어 쓴 글자, 보이지 않는 글자.
const MAGIC = { ".png": "89504e47", ".jpg": "ffd8ff", ".webp": "52494646", ".woff": "774f4646", ".ico": "00000100" };
// 브라우저는 세미콜론이 없는 숫자 참조도 글자로 바꾼다. 전화번호 사이에 올 수 있는 이름 참조도 푼다.
const NAMED = { nbsp: " ", ensp: " ", emsp: " ", thinsp: " ", hyphen: "-", dash: "-", ndash: "-", mdash: "-", minus: "-", period: ".", plus: "+", lpar: "(", rpar: ")", shy: "", zwnj: "", zwj: "" };
const chr = (n) => { try { return String.fromCodePoint(n); } catch { return ""; } };
export function plain(b) {
  const t = b[0] === 0xff && b[1] === 0xfe ? b.toString("utf16le") : b[0] === 0xfe && b[1] === 0xff ? Buffer.from(b.subarray(0, b.length & ~1)).swap16().toString("utf16le") : b.toString("utf8");
  return t.replace(/\\u([0-9a-f]{4})/gi, (_, h) => chr(parseInt(h, 16))).replace(/&#x([0-9a-f]{1,6});?/gi, (_, h) => chr(parseInt(h, 16))).replace(/&#(\d{1,7});?/g, (_, n) => chr(+n)).replace(/&([a-z]{2,8});/gi, (m, n) => NAMED[n.toLowerCase()] ?? m).replace(/(?:%[0-9a-f]{2})+/gi, (m) => { try { return decodeURIComponent(m); } catch { return m; } }).normalize("NFKC").replace(/[\u00ad\u200b-\u200f\u2060\ufeff]/g, "");
}
// 그림·글꼴 안의 글(EXIF·XMP·주석)은 저장 방식이 여러 가지라 파일 전체를 UTF-8·UTF-16 으로 풀어 보고, PNG 의 압축된 글 덩어리는 풀어서 본다.
const swap = (b) => Buffer.from(b.subarray(0, b.length & ~1)).swap16().toString("utf16le");
function packed(b) {
  const parts = []; let broken = false;
  for (let i = 8; i + 8 <= b.length; i += 12 + b.readUInt32BE(i)) {
    const type = b.toString("latin1", i + 4, i + 8), d = b.subarray(i + 8, i + 8 + b.readUInt32BE(i));
    if (!["zTXt", "iTXt", "iCCP"].includes(type)) continue;
    let p = d.indexOf(0) + 1, zip = true;
    if (type === "iTXt") { zip = d[p] === 1; p = d.indexOf(0, p + 2) + 1; p = d.indexOf(0, p) + 1; } else p += 1;
    if (!zip) continue;
    try { parts.push(zlib.inflateSync(d.subarray(p), { maxOutputLength: 1 << 24 })); } catch { broken = true; }
  }
  return { parts, broken };
}
// EXIF(TIFF) 의 GPS 디렉터리를 숫자 태그로 찾는다. 가리키는 곳을 읽을 수 없어도 위치 정보가 있는 것으로 본다.
export function hasGps(b) {
  for (const [magic, le] of [["49492a00", true], ["4d4d002a", false]]) {
    const mark = Buffer.from(magic, "hex");
    for (let base = b.indexOf(mark); base >= 0; base = b.indexOf(mark, base + 1)) {
      const u16 = (o) => (le ? b.readUInt16LE(o) : b.readUInt16BE(o)), u32 = (o) => (le ? b.readUInt32LE(o) : b.readUInt32BE(o));
      if (base + 8 > b.length) continue;
      const seen = new Set();
      for (let ifd = base + u32(base + 4); ifd > base && ifd + 2 <= b.length && !seen.has(ifd);) {
        seen.add(ifd); const n = u16(ifd);
        for (let e = ifd + 2; e < ifd + 2 + 12 * n && e + 12 <= b.length; e += 12) {
          if (u16(e) !== 0x8825) continue;
          const g = base + u32(e + 8); if (g + 2 > b.length) return true;
          for (let k = 0; k < u16(g); k++) { const t = g + 2 + 12 * k; if (t + 12 > b.length || u16(t) !== 0) return true; }
        }
        const next = ifd + 2 + 12 * n; if (next + 4 > b.length || !u32(next)) break; ifd = base + u32(next);
      }
    }
  }
  return false;
}
function binary(b, x) {
  const found = new Set(), photo = x !== ".woff" && x !== ".ico", { parts, broken } = x === ".png" ? packed(b) : { parts: [], broken: false };
  if (!b.toString("hex", 0, 8).startsWith(MAGIC[x])) found.add("그림·글꼴이 아님");
  if (broken) found.add("읽을 수 없는 그림 정보");
  for (const p of [b, ...parts]) {
    const views = [p.toString("latin1"), plain(p), ...[p, p.subarray(1)].flatMap((q) => [q.toString("utf16le"), swap(q)]).map((s) => s.normalize("NFKC"))];
    for (const [k, re] of TEXT) if (views.some((v) => re.test(v))) found.add(k);
    if (photo && (p.includes("GPSL") || hasGps(p))) found.add("사진 위치 정보");
  }
  return [...found];
}
export function inspect(dir) {
  const bad = []; let files = 0;
  for (const e of fs.readdirSync(dir, { recursive: true, withFileTypes: true })) {
    const full = path.join(e.parentPath, e.name), rel = path.relative(dir, full).split(path.sep).join("/");
    if (e.isSymbolicLink()) { bad.push(rel + ": 바로가기"); continue; } if (NAME.test(rel)) bad.push(rel + ": 이름"); { const n = plain(Buffer.from(rel)); for (const [k, re] of TEXT) if (re.test(n) || re.test(rel)) bad.push(rel + ": 이름에 " + k); } if (e.isDirectory()) continue;
    files++; const x = path.extname(e.name).toLowerCase(); if (!KIND.has(x) && !BARE.has(e.name)) { bad.push(rel + ": 종류"); continue; }
    const b = fs.readFileSync(full);
    if (MAGIC[x]) { for (const k of binary(b, x)) bad.push(rel + ": " + k); continue; }
    const t = plain(b), raw = b.toString("utf8"); if (t.includes("\0")) bad.push(rel + ": 읽을 수 없는 글"); for (const [k, re] of TEXT) if (re.test(t) || re.test(raw)) bad.push(rel + ": " + k);
  }
  return { files, bad };
}

// 주석·스크립트 등을 뺀 실제 form 요소만 본다: Netlify 등록 속성, 신청서 이름, 허니팟 속성과 그 입력칸.
const ATTRS = `((?:[^>"']|"[^"]*"|'[^']*')*)`;
const attrs = (s) => new Map([...s.matchAll(/([^\s"'=\/<>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g)].map((m) => [m[1].toLowerCase(), m[2] ?? m[3] ?? m[4] ?? ""]));
export function formNames(html) {
  const live = html.replace(/<!--[\s\S]*?(?:-->|$)|(<(script|style|template|textarea)\b[^>]*>)[\s\S]*?(?:<\/\2\s*>|$)/gi, (_, open) => open ?? "");
  const names = [];
  for (const [, head, body] of live.matchAll(new RegExp(`<form(?=[\\s/>])${ATTRS}>([\\s\\S]*?)<\\/form\\s*>`, "gi"))) {
    const a = attrs(head), registered = a.has("netlify") || a.get("data-netlify") === "true";
    const trap = a.get("netlify-honeypot") ?? a.get("data-netlify-honeypot");
    const field = [...body.matchAll(new RegExp(`<(?:input|textarea)(?=[\\s/>])${ATTRS}>`, "gi"))].some((m) => attrs(m[1]).get("name") === "hp");
    if (registered && trap === "hp" && field && a.get("name")) names.push(a.get("name"));
  }
  return names;
}

export function build(root, out) {
  const names = fs.readdirSync(root), odd = names.filter((n) => !PUBLIC.includes(n) && !INTERNAL.includes(n) && !n.startsWith("."));
  if (odd.length) throw new Error("공개인지 내부인지 정하지 않은 이름: " + odd.join(", "));
  const gone = PUBLIC.filter((n) => !names.includes(n)); if (gone.length) throw new Error("있어야 할 공개 파일이 없음: " + gone.join(", "));
  fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out); for (const n of PUBLIC) fs.cpSync(path.join(root, n), path.join(out, n), { recursive: true });
  const { files, bad } = inspect(out); if (bad.length) { fs.rmSync(out, { recursive: true, force: true }); throw new Error("공개하면 안 되는 것 " + bad.length + "개: " + bad.slice(0, 8).join(", ")); }
  const found = new Set();
  for (const f of fs.readdirSync(out, { recursive: true })) { if (f.endsWith(".html")) for (const n of formNames(fs.readFileSync(path.join(out, f), "utf8"))) found.add(n); }
  const lost = FORMS.filter((n) => !found.has(n)); if (lost.length) throw new Error("신청서 정의가 빠짐: " + lost.join(", "));
  return { files, forms: [...found].sort() };
}
if (process.argv[1] && import.meta.url.endsWith(path.basename(process.argv[1]))) { const r = build(process.cwd(), path.join(process.cwd(), "dist")); console.log("게시 파일 " + r.files + "개, 신청서 " + r.forms.length + "종: " + r.forms.join(", ")); }
