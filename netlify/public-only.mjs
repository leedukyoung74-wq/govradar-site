// 게시할 것만 dist 로 복사한다. 처음 보는 이름이 있으면 게시를 멈춘다(내부 파일이 새로 생겨 섞이는 것을 막는다).
import fs from "node:fs"; import path from "node:path";
export const PUBLIC = ["404.html", "_headers", "_redirects", "ar", "assets", "data", "embed.js", "embed", "en", "es", "favicon.ico", "feeds", "fr", "id", "index.html", "ko", "llms.txt", "robots.txt", "sitemap.xml", "vi", "widget"];
export const INTERNAL = ["README.md", "docs", "govradar_daily.py", "netlify", "netlify.toml", "ops", "quality", "review", "scripts", "tests", "node_modules", "dist"];
export const FORMS = ["consortium", "contract-request", "expert-apply", "feedback", "gcsme-member", "order", "partner-apply", "unlock"];

export function build(root, out) {
  const names = fs.readdirSync(root), odd = names.filter((n) => !PUBLIC.includes(n) && !INTERNAL.includes(n) && !n.startsWith("."));
  if (odd.length) throw new Error("공개인지 내부인지 정하지 않은 이름: " + odd.join(", "));
  const gone = PUBLIC.filter((n) => !names.includes(n)); if (gone.length) throw new Error("있어야 할 공개 파일이 없음: " + gone.join(", "));
  fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out); for (const n of PUBLIC) fs.cpSync(path.join(root, n), path.join(out, n), { recursive: true });
  const found = new Set(); let files = 0;
  for (const f of fs.readdirSync(out, { recursive: true })) { files++; if (f.endsWith(".html")) for (const m of fs.readFileSync(path.join(out, f), "utf8").matchAll(/<form\b[^>]*>/g)) if (/\bnetlify\b/.test(m[0]) && /netlify-honeypot="hp"/.test(m[0])) found.add(/\bname="([^"]+)"/.exec(m[0])?.[1]); }
  const lost = FORMS.filter((n) => !found.has(n)); if (lost.length) throw new Error("신청서 정의가 빠짐: " + lost.join(", "));
  return { files, forms: [...found].sort() };
}
if (process.argv[1] && import.meta.url.endsWith(path.basename(process.argv[1]))) { const r = build(process.cwd(), path.join(process.cwd(), "dist")); console.log("게시 파일 " + r.files + "개, 신청서 " + r.forms.length + "종: " + r.forms.join(", ")); }
