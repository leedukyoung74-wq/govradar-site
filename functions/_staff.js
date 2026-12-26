// 담당자만 여는 화면. 이미 쓰는 회원 로그인(Netlify Identity)을 그대로 쓰고 새 계정·열쇠를 만들지 않는다.
// 서버가 로그인 표를 직접 확인한 뒤에만 본문을 보낸다. 확인하지 못하면(장애 포함) 열어 주지 않는다.
const IDENTITY = "https://wmm-govradar.netlify.app/.netlify/identity/user";
const OWNER = "leedukyoung74@gmail.com";        // 공식 대표 이메일. 이메일 확인을 마친 계정만
const HEAD = { "cache-control": "private, no-store", "x-robots-tag": "noindex, nofollow", "vary": "authorization", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer", "x-frame-options": "DENY" };

export async function isStaff(token, get = fetch) {
  if (!/^[\w-]+\.[\w-]+\.[\w-]+$/.test(token || "") || token.length > 8192) return false;
  try {
    const r = await get(IDENTITY, { headers: { authorization: "Bearer " + token }, redirect: "manual", signal: AbortSignal.timeout(8000) });
    if (r.status !== 200) return false;
    const u = await r.json(), roles = u && u.app_metadata && u.app_metadata.roles;
    if (!u || !u.confirmed_at) return false;
    return (Array.isArray(roles) && roles.includes("admin")) || String(u.email || "").toLowerCase() === OWNER;
  } catch (e) { return false; }
}

const DOOR = `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>담당자 화면</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b1424;color:#fff;font:16px/1.7 "NEXON Lv1 Gothic OTF","Nexon Lv1 Gothic",sans-serif;word-break:keep-all}main{padding:24px;max-width:420px}h1{font-size:24px;margin:0 0 12px}[hidden],body>:not(main){display:none!important}a{display:inline-block;margin-top:20px;padding:12px 20px;background:#fff;color:#0b1424;text-decoration:none}</style></head>
<body><main><h1>담당자 화면입니다</h1><p id="m">로그인을 확인하고 있습니다.</p><a id="g" href="/welcome/login/" hidden>로그인하기</a></main>
<script src="/assets/auth.js"></script><script>(async function(){var m=document.getElementById("m"),g=document.getElementById("g");
function stop(t,b){m.textContent=t;g.hidden=!b}
try{var t=window.WMMAuth&&await window.WMMAuth.token();if(!t)return stop("대표와 담당자만 볼 수 있습니다. 로그인한 뒤 이 주소를 다시 여십시오.",true);
var r=await fetch(location.pathname,{headers:{authorization:"Bearer "+t},cache:"no-store"});if(r.status!==200)return stop("이 계정에는 볼 권한이 없습니다.",false);
var h=await r.text();document.open();document.write(h);document.close()}catch(e){stop("지금은 확인할 수 없습니다. 잠시 뒤 다시 여십시오.",false)}})()</script></body></html>`;

export function staff(html, get) {
  return async ({ request }) => {
    if (request.method !== "GET" && request.method !== "HEAD") return new Response(null, { status: 405, headers: { ...HEAD, allow: "GET, HEAD" } });
    const at = new URL(request.url).pathname;
    if (!/^\/[a-z]+\/?$/.test(at)) return new Response("Not found", { status: 404, headers: { ...HEAD, "content-type": "text/plain" } });
    const h = request.headers.get("authorization") || "", ok = h.startsWith("Bearer ") && await isStaff(h.slice(7), get);
    const out = { ...HEAD, "content-type": "text/html; charset=utf-8" };
    if (ok) return new Response(request.method === "HEAD" ? null : html, { status: 200, headers: out });
    return new Response(request.method === "HEAD" ? null : DOOR, { status: h ? 403 : 401, headers: out });
  };
}
