/* 다른 사이트(www.wmm-hoa.com)·체험 화면 안에 지도만 띄우는 보기: 주소에 ?embed=1 이 있을 때만 동작.
   사용: <script src="/assets/embed.js" data-t="stage"></script> — data-t 는 남길 영역의 id. */
(function () {
  if (!/[?&]embed=1\b/.test(location.search)) return;
  var me = document.currentScript, id = (me && me.getAttribute("data-t")) || "stage";
  var root = document.documentElement; root.classList.add("emb");
  var big = /[?&]full=1\b/.test(location.search), ko = (root.lang || "ko").indexOf("ko") === 0;
  if (big) root.classList.add("emb-big");
  var st = document.createElement("style");
  st.textContent = "html.emb,html.emb body{margin:0!important;padding:0!important;overflow:hidden!important;background:#05070a}" +
    "html.emb .gvh,html.emb .gvh-sub,html.emb header,html.emb footer,html.emb .gs{display:none!important}" +
    "html.emb #" + id + "{margin:0!important;min-height:100vh}" +
    "html.emb .stage{height:100vh!important;min-height:0!important;display:block!important}html.emb .stage .mapbox{position:absolute!important;inset:0!important;height:auto!important}" +
    "html.emb .hud.tl,html.emb .hud.tr,html.emb .hud.hint,html.emb .hud.tick{display:none!important}" +
    "html.emb .hud.chips{position:absolute!important;left:8px!important;right:auto!important;top:auto!important;bottom:8px!important;padding:0!important;max-width:calc(100% - 130px)}" +
    "html.emb .cmap{padding:8px 0 0!important;min-height:100vh;border:0!important}html.emb .cm-wrap{padding:0 8px!important}html.emb .cm-eb,html.emb .cmap h2,html.emb .cm-sub{display:none!important}html.emb .cm-head{margin-bottom:6px!important}" +
    "html.emb-big body{padding-top:58px!important}html.emb-big .stage,html.emb-big .cmap{height:calc(100vh - 58px)!important;min-height:0!important}" +
    ".emb-bar{position:fixed;left:0;right:0;top:0;height:58px;z-index:100;display:flex;align-items:center;gap:14px;padding:0 16px;background:#fff;border-bottom:1px solid #e5e5e5;font:700 15px/1.3 'WMM Nexon','Apple SD Gothic Neo',sans-serif;color:#0B1F3A}" +
    ".emb-bar img{height:38px;width:auto;display:block}.emb-bar .t{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.emb-bar a.m{background:#0B1F3A;color:#fff;border-radius:999px;padding:8px 16px;text-decoration:none;font-size:14px;white-space:nowrap}" +
    ".emb-full{position:fixed;right:10px;bottom:10px;z-index:99;background:rgba(5,7,10,.78);color:#fff;border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:6px 14px;font:700 13px/1.4 sans-serif;text-decoration:none}";
  (document.head || root).appendChild(st);
  var full = location.pathname + location.search.replace(/([?&])(embed|full)=1/g, "$1").replace(/[?&]+$/, "").replace(/\?&+/, "?");
  var bigUrl = location.pathname + "?embed=1&full=1";
  var TITLE = { stage: ko ? "지금 세계에서 일어나는 일 — 실시간" : "What is happening in the world — live", map: ko ? "뉴스에 나온 사이버 사건 — 실시간" : "Cyber incidents in the news — live" };
  function hide() {
    var t = document.getElementById(id); if (!t) return;
    var n = t;
    while (n && n !== document.body) {
      var p = n.parentNode;
      [].forEach.call(p.children, function (c) { if (c !== n && c.tagName !== "SCRIPT" && c.tagName !== "STYLE" && !c.classList.contains("emb-full") && !c.classList.contains("emb-bar") && c.id !== "tip" && c.id !== "cmtip") c.style.display = "none"; });
      n = p;
    }
    if (big && !document.querySelector(".emb-bar")) {
      var b = document.createElement("div"); b.className = "emb-bar";
      b.innerHTML = '<a href="' + (ko ? "/start/" : "/start/en/") + '" aria-label="GOV RADAR"><img src="/assets/logo-h.webp" alt="GOV RADAR"></a><span class="t">' + TITLE[id] + '</span><a class="m" href="' + full + '">' + (ko ? "자세한 설명 보기" : "See details") + '</a>';
      document.body.appendChild(b);
    }
    if (!big && !document.querySelector("a.emb-full")) {
      var a = document.createElement("a"); a.className = "emb-full"; a.href = bigUrl; a.target = "_blank"; a.rel = "noopener";
      a.textContent = ko ? "전체 화면" : "Full screen";
      document.body.appendChild(a);
    }
  }
  // 지도 안 링크는 새 탭에서 원래 페이지로(숨긴 아래 설명으로 이동해야 하므로)
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]"); if (!a || a.closest(".emb-full,.emb-bar")) return;
    var h = a.getAttribute("href"); if (!h) return;
    e.preventDefault();
    window.open(h.charAt(0) === "#" ? full + h : a.href, "_blank", "noopener");
  }, true);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", hide); else hide();
  addEventListener("load", hide); setTimeout(hide, 800);
  // 실시간: 10분마다 새 자료로 다시 그림
  setTimeout(function () { location.reload(); }, 600000);
})();
