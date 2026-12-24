// 옛 주소(wmm-govradar.netlify.app)의 화면을 새 공식 주소로 넘긴다.
// 이 사이트는 회원 로그인(/.netlify/identity)과 신청서 접수(POST)를 계속 맡으므로 화면 보기(GET·HEAD)만 다룬다.
// _redirects 의 전체 이동 규칙은 POST 까지 옮겨 신청서 접수를 끊기 때문에 쓰지 않는다.
const NEW = "https://radar.wmm-hoa.com";
const STATUS = 302;                             // 임시 이동. 운영에서 문제없음을 확인한 뒤 301 로 바꾼다
const INTERNAL = /^\/(?:review|quality|ops|scripts|docs|netlify|tests|\.github|README\.md|govradar_daily\.py)(?:\/|$)/i;

export default (request) => {
  if (request.method !== "GET" && request.method !== "HEAD") return;
  const u = new URL(request.url); let path = u.pathname;
  try { path = decodeURIComponent(path); } catch { /* 풀 수 없으면 그대로 본다 */ }
  path = path.replace(/\/{2,}/g, "/");
  if (path.startsWith("/.netlify/")) return;
  if (INTERNAL.test(path)) return new Response("Not found", { status: 404, headers: { "content-type": "text/plain", "cache-control": "no-store", "x-robots-tag": "noindex" } });
  if (!u.hostname.endsWith(".netlify.app")) return;      // 비상시 radar 주소를 다시 이 사이트로 돌려도 제자리 돌기가 생기지 않게
  return new Response(null, { status: STATUS, headers: { location: NEW + u.pathname + u.search, "cache-control": "no-store" } });
};

export const config = { path: "/*", excludedPath: "/.netlify/*", method: ["GET", "HEAD"], onError: "bypass" };
