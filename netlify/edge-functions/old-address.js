// 옛 주소(wmm-govradar.netlify.app)의 화면을 새 공식 주소로 넘긴다.
// 이 사이트는 회원 로그인(/.netlify/identity)과 신청서 접수(POST)를 계속 맡으므로 화면 보기(GET)만 다룬다. Netlify 는 여기에 HEAD 를 적으면 배포를 거절한다.
// 이 규칙이 고장 나면 화면을 보여 주지 않고 오류로 답한다(로그인·신청서는 이 규칙을 지나지 않아 영향이 없다). 내부 파일은 게시물에서도 뺐다(netlify/public-only.mjs).
// _redirects 의 전체 이동 규칙은 POST 까지 옮겨 신청서 접수를 끊기 때문에 쓰지 않는다.
const NEW = "https://radar.wmm-hoa.com", OLD = "wmm-govradar.netlify.app";
const STATUS = 302;                             // 임시 이동. 운영에서 문제없음을 확인한 뒤 301 로 바꾼다
const INTERNAL = /^\/(?:review|quality|ops|scripts|docs|netlify|netlify\.toml|node_modules|dist|tests|\.github|README\.md|govradar_daily\.py)(?:\/|$)/i;

export default (request) => {
  if (request.method !== "GET") return;
  const u = new URL(request.url); let path = u.pathname;
  try { path = decodeURIComponent(path); } catch { /* 풀 수 없으면 그대로 본다 */ }
  path = path.replace(/\/{2,}/g, "/");
  if (path.startsWith("/.netlify/")) return;
  if (INTERNAL.test(path)) return new Response("Not found", { status: 404, headers: { "content-type": "text/plain", "cache-control": "no-store", "x-robots-tag": "noindex" } });
  if (u.hostname !== OLD) return;      // 옛 주소 하나만 넘긴다: 미리보기·가지 주소에서는 바뀐 화면을 그대로 볼 수 있고, 비상시 radar 주소를 이 사이트로 돌려도 제자리 돌기가 없다
  return new Response(null, { status: STATUS, headers: { location: NEW + u.pathname + u.search, "cache-control": "no-store" } });
};

export const config = { path: "/*", excludedPath: "/.netlify/*", method: "GET", onError: "fail" };
