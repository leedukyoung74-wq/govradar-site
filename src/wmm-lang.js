/* GOV RADAR 한 언어 표시 (2026-12-25)
   고른 언어가 아닌 글을 그 언어로 바꾼다. 번역본이 있으면 번역본을, 없으면 그 언어로 쓴 안내 제목을 보여 준다.
   원문은 지우지 않는다. "원문으로 보기"를 누르면 그대로 나온다. 번역본은 자동 번역이며 참고용이라고 화면에 밝힌다.
   회사 이름·사람 이름·웹 주소·사진 출처는 고유한 이름이므로 바꾸지 않는다. */
(function (root, make) { var x = make(); if (typeof module === "object" && module.exports) module.exports = x; else x.start(root); })(this, function () {
  "use strict";
  var LANGS = ["ko", "en", "es", "fr", "ar", "vi", "id"];
  var BASE = "https://raw.githubusercontent.com/leedukyoung74-wq/govradar-site/data/tr/pack/";
  var T = {
    ko: { o: "해외 발주기관", g: "현지 공식기관", CW: "공사 입찰 공고", GO: "물품 구매 공고", CS: "컨설팅 용역 공고", NC: "일반 용역 공고", t: "입찰 공고", a: "낙찰 결과", p: "개발 사업", w: "기사·자료", wait: "제목 번역 준비 중", bar: "외국어 제목은 자동 번역으로 보여 줍니다. 참고용이니 신청 전에 원문을 확인하세요.", on: "원문으로 보기", off: "번역으로 보기" },
    en: { o: "Overseas buyer", g: "Official local body", CW: "Works tender", GO: "Goods tender", CS: "Consulting tender", NC: "Services tender", t: "Tender notice", a: "Contract award", p: "Development project", w: "Article or document", wait: "title translation pending", bar: "Titles in other languages are machine-translated for reference. Check the original before you apply.", on: "Show originals", off: "Show translations" },
    es: { o: "Entidad contratante extranjera", g: "Organismo oficial local", CW: "Licitación de obras", GO: "Licitación de bienes", CS: "Licitación de consultoría", NC: "Licitación de servicios", t: "Aviso de licitación", a: "Contrato adjudicado", p: "Proyecto de desarrollo", w: "Artículo o documento", wait: "traducción del título pendiente", bar: "Los títulos en otros idiomas se muestran con traducción automática de referencia. Consulte el original antes de presentarse.", on: "Ver originales", off: "Ver traducciones" },
    fr: { o: "Acheteur public étranger", g: "Organisme officiel local", CW: "Appel d'offres de travaux", GO: "Appel d'offres de fournitures", CS: "Appel d'offres de conseil", NC: "Appel d'offres de services", t: "Avis d'appel d'offres", a: "Marché attribué", p: "Projet de développement", w: "Article ou document", wait: "traduction du titre en attente", bar: "Les titres en d'autres langues sont traduits automatiquement à titre indicatif. Vérifiez l'original avant de répondre.", on: "Voir les originaux", off: "Voir les traductions" },
    ar: { o: "جهة متعاقدة أجنبية", g: "جهة رسمية محلية", CW: "مناقصة أشغال", GO: "مناقصة توريد", CS: "مناقصة استشارات", NC: "مناقصة خدمات", t: "إعلان مناقصة", a: "عقد مُرسى", p: "مشروع تنموي", w: "مقال أو وثيقة", wait: "ترجمة العنوان قيد الإعداد", bar: "تُعرض العناوين المكتوبة بلغات أخرى بترجمة آلية للاسترشاد. راجع النص الأصلي قبل التقديم.", on: "عرض النص الأصلي", off: "عرض الترجمة" },
    vi: { o: "Bên mời thầu nước ngoài", g: "Cơ quan chính thức sở tại", CW: "Mời thầu xây lắp", GO: "Mời thầu hàng hóa", CS: "Mời thầu tư vấn", NC: "Mời thầu dịch vụ", t: "Thông báo mời thầu", a: "Hợp đồng đã trao", p: "Dự án phát triển", w: "Bài viết hoặc tài liệu", wait: "đang chờ dịch tiêu đề", bar: "Tiêu đề bằng ngôn ngữ khác được dịch tự động để tham khảo. Hãy xem bản gốc trước khi dự thầu.", on: "Xem bản gốc", off: "Xem bản dịch" },
    id: { o: "Instansi pembeli luar negeri", g: "Lembaga resmi setempat", CW: "Tender pekerjaan konstruksi", GO: "Tender barang", CS: "Tender konsultansi", NC: "Tender jasa", t: "Pengumuman tender", a: "Kontrak yang diberikan", p: "Proyek pembangunan", w: "Artikel atau dokumen", wait: "terjemahan judul menyusul", bar: "Judul dalam bahasa lain ditampilkan dengan terjemahan mesin sebagai rujukan. Periksa aslinya sebelum mendaftar.", on: "Lihat aslinya", off: "Lihat terjemahan" }
  };
  var STOP = {
    en: "the of and for to in with on by from at is are project program services supply procurement construction development",
    fr: "le la les des du de et pour en sur aux une un travaux fourniture",
    es: "el los las del de y para en con una un servicios suministro obras",
    vi: "và của cho các về dự án tại những trong được", id: "dan untuk di yang dengan pengadaan proyek dalam pada",
    pt: "os da dos das de e para em com uma um serviços", ro: "și de pentru în servicii lucrări", sv: "och för av till med samt", de: "der die das und für von im mit", it: "il di della per e servizi", nl: "het en van voor een", cs: "na pro ve dodávka", pl: "do dostawa usługi"
  };
  Object.keys(STOP).forEach(function (k) { STOP[k] = STOP[k].split(" "); });
  var OTHER = /[\uac00-\ud7a3\u0600-\u06ff\u0400-\u04ff\u4e00-\u9fff\u3040-\u30ff\u0370-\u03ff\u0590-\u05ff\u0e00-\u0e7f\u0900-\u097f]/g;

  function key(s) { // cyrb53. tools/lang_pack.py 와 같은 값이어야 한다
    var a = 0xdeadbeef, b = 0x41c6ce57, i, c;
    for (i = 0; i < s.length; i++) { c = s.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909); b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36);
  }
  function words(t) { return t.toLowerCase().match(/[a-z\u00c0-\u024f\u1e00-\u1eff]+/g) || []; }
  function foreign(t, L) {
    var o = (t.match(OTHER) || []).length, w = words(t);
    if (L === "ko") return !/[\uac00-\ud7a3]/.test(t) && (o > 1 || w.join("").length > 2);
    if (L === "ar") return !/[\u0600-\u06ff]/.test(t) && (o > 1 || w.join("").length > 2);
    if (o * 2 > w.join("").length) return o > 1;
    if (w.join("").length < 3) return false;
    var best = 0, who = "", s = {};
    Object.keys(STOP).forEach(function (k) { s[k] = w.filter(function (x) { return STOP[k].indexOf(x) >= 0; }).length; if (s[k] > best) { best = s[k]; who = k; } });
    if (s[L] && s[L] >= best) return false;
    return best ? who !== L : L !== "en";
  }
  function type(t) { // 공고 자료에 유형이 없을 때만 제목으로 고른다. 확실하지 않으면 그냥 '입찰 공고'
    t = t.toLowerCase();
    if (/consult|technical assistance|feasib|\bstudy\b|supervision|advis|asesor|conseil|études?\b/.test(t)) return "CS";
    if (/construct|rehabilit|\bworks?\b|civil work|travaux|\bobras?\b|lucrări|renovat|building of/.test(t)) return "CW";
    if (/suppl(y|ies)|procurement of|purchase|deliver|equipment|fourniture|suministro|dodávka|furnizare/.test(t)) return "GO";
    return "t";
  }
  function codeOf(li) { var s = li.querySelector(":scope > small"), c = s && s.getAttribute("data-wl-code"); if (s && !c) { c = s.textContent.trim(); s.setAttribute("data-wl-code", c); } return c || ""; }
  function kind(e) { // 이 자리의 글이 제목이면 무슨 제목인지. 제목 자리가 아니면 null
    var li = e.closest("li,tr,.card"), a = e.closest("a[href]") || (li && li.querySelector("a.src[href]")), h = a ? a.getAttribute("href") : "";
    if (e.closest("#ci-al2,#at")) return e.matches("a,.hm,.hm *") ? "a" : null;
    if (e.closest("#ci-pl,#ci-vl")) return e.matches("a") ? "p" : null;
    if (e.matches(".tt > b, .thot > b, .tpast > b, .thot a > b")) return (li && li.dataset && T.ko[li.dataset.pg]) ? li.dataset.pg : "";
    if (e.closest("a.gl-nw")) return e.matches("b") ? "w" : null;
    if (e.matches(".tt > small")) return "o";
    if (e.closest("div.cards") && e.matches("a.card > p")) return "g";
    if (li && e.matches("li > a") && li.querySelector(":scope > small") && /^(@|[a-z]+(_[a-z]+)*$)/.test(codeOf(li))) return "g";
    if (e.matches("h3") && li && li.querySelector('a[href*="procurement-detail"]')) return "a";
    if (!/^https?:/.test(h) || !e.closest("a")) return null;
    if (/project-detail/.test(h)) return "p";
    if (/procurement-detail|ted\.europa|find-tender|contractsfinder|prozorro|sam\.gov|canadabuys/.test(h)) return e.closest("small") ? null : "";
    return e.closest("li,ol,ul") && e.textContent.trim().split(/\s+/).length > 3 ? "w" : null;
  }
  var lands = {};
  function land(L) { // 영어 나라 이름 → 고른 언어의 나라 이름 (브라우저에 든 이름표를 쓴다)
    if (lands[L]) return lands[L];
    var m = {}; lands[L] = m;
    try { var en = new Intl.DisplayNames(["en"], { type: "region" }), to = new Intl.DisplayNames([L], { type: "region" }), A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ", i, j, c, n;
      for (i = 0; i < 26; i++) for (j = 0; j < 26; j++) { c = A[i] + A[j]; n = en.of(c); if (n && n !== c && !m[n]) m[n] = to.of(c); } } catch (e) { }
    return m;
  }
  var ALIAS = { "Cabo Verde": "Cape Verde", "Turkey": "T\u00fcrkiye", "Turkiye": "T\u00fcrkiye", "Gambia, The": "Gambia", "Congo, Democratic Republic of": "Congo - Kinshasa", "Congo, Republic of": "Congo - Brazzaville", "Egypt, Arab Republic of": "Egypt", "Viet Nam": "Vietnam", "Cote d'Ivoire": "C\u00f4te d\u2019Ivoire", "C\u00f4te d'Ivoire": "C\u00f4te d\u2019Ivoire", "Kyrgyz Republic": "Kyrgyzstan", "Lao People's Democratic Republic": "Laos", "Yemen, Republic of": "Yemen", "Russian Federation": "Russia", "Korea, Republic of": "South Korea", "Slovak Republic": "Slovakia", "Czech Republic": "Czechia" };
  function frame(t, dict) { // 숫자·날짜만 다른 문구: 번역표에 # 로 적힌 틀에 숫자를 차례로 넣는다. 숫자 개수가 다르면 쓰지 않는다
    if (t.indexOf("#") >= 0) return null; var n = [], k = t.replace(/\d[\d.,:-]*\d|\d/g, function (m) { n.push(m); return "#"; }), d = n.length ? dict[key(k)] : null;
    return d && d.split("#").length - 1 === n.length ? d.replace(/#/g, function () { return n.shift(); }) : null;
  }
  function named(q, dict, names) { var a = ALIAS[q] || q; return dict[key(q)] || frame(q, dict) || names[a] || names[a.replace(/ and /g, " & ")] || null; }
  function commas(p, dict, names) { // 쉼표가 든 분야 이름이 있어 긴 것부터 맞춘다. 하나라도 모르면 null
    var w = p.split(", "), out = [], i = 0, j, d;
    while (i < w.length) { for (j = w.length; j > i; j--) { d = named(w.slice(i, j).join(", ").trim(), dict, names); if (d) break; } if (j === i) return null; out.push(d); i = j; }
    return out.join(", ");
  }
  function parts(t, L, dict) { // "회사 (Kenya) · 금액", "분야, 분야", "언론사 - 제목 (날짜)" 처럼 이어 붙인 글은 아는 조각만 바꾼다
    var names = land(L), ch = false, m = /^(.{2,60}?) ([-\u2013\u2014]) (.+)$/.exec(t), d = m && (dict[key(m[3])] || null);
    if (d) return m[1] + " " + m[2] + " " + d;
    var out = t.split(/( ?\u00b7 ?)/).map(function (p) {
      var q = p.trim(); if (!q || q === "\u00b7") return p;
      var x = commas(q, dict, names); if (x && x !== q) { ch = true; return p.replace(q, function () { return x; }); }
      return p.replace(/\(([A-Z][^()]{2,40})\)/g, function (all, c) { var y = named(c, dict, names); if (y && y !== c) { ch = true; return "(" + y + ")"; } return all; });
    }).join("");
    return ch ? out : null;
  }
  function render(t, L, dict, k) { var m; // 바꿀 글을 돌려준다. 바꾸지 않을 글이면 null
    var d = dict[key(t)] || (/ \u00b7$/.test(t) && dict[key(t.slice(0, -2))] && dict[key(t.slice(0, -2))] + " \u00b7") || frame(t, dict); if (d) return { x: d, how: "tr" };
    if (k == null) { d = foreign(t, L) || / · |\(/.test(t) ? parts(t, L, dict) : null; return d ? { x: d, how: "part" } : null; }
    if (!foreign(t, L)) return null;
    if (k === "o" || k === "g") { m = /( ?\u00b7 ?)$/.exec(t); return { x: T[L][k] + (m ? m[1] : ""), how: "wait" }; }
    d = parts(t, L, dict); if (d && k === "w") return { x: d, how: "tr" };
    var w = T[L]; m = k === "w" && /^(.{2,48}?) (?:[-–—]) \S/.exec(t); var dt = /\((\d{4}(?:-\d\d){0,2})\)\s*$/.exec(t);
    return { x: (m && k === "w" ? m[1] + " " : "") + w[k || type(t)] + (dt ? " (" + dt[1] + ")" : "") + " · " + w.wait, how: "wait" };
  }
  var PAGE = { // 탭 제목에 나라 이름이 든 두 틀: 나라 쪽, 정부에 파는 법 안내
    ko: ["{}: 정부 사업·입찰·ODA", "{} 정부에 파는 법"], es: ["{}: proyectos de gobierno, licitaciones y ODA", "C\u00f3mo vender al gobierno: {}"], fr: ["{} : projets publics, appels d'offres et APD", "Vendre au gouvernement : {}"],
    ar: ["{}: \u0627\u0644\u0645\u0634\u0627\u0631\u064a\u0639 \u0627\u0644\u062d\u0643\u0648\u0645\u064a\u0629 \u0648\u0627\u0644\u0645\u0646\u0627\u0642\u0635\u0627\u062a \u0648\u0627\u0644\u0645\u0633\u0627\u0639\u062f\u0627\u062a", "\u0643\u064a\u0641 \u062a\u0628\u064a\u0639 \u0644\u0644\u062d\u0643\u0648\u0645\u0629: {}"], vi: ["{}: d\u1ef1 \u00e1n ch\u00ednh ph\u1ee7, g\u00f3i th\u1ea7u v\u00e0 ODA", "C\u00e1ch b\u00e1n h\u00e0ng cho ch\u00ednh ph\u1ee7: {}"], id: ["{}: proyek pemerintah, tender, dan ODA", "Cara menjual kepada pemerintah: {}"]
  };
  function title(t, L, dict) { // 브라우저 탭 제목. 앞뒤의 GOV RADAR 는 그대로 둔다. 모르는 제목이면 null
    var m = /^(GOV RADAR \u00b7 )?(.+?)( [|\u00b7] GOV RADAR)?$/.exec(t || ""), q, d, n; if (!m) return null; q = m[2]; d = dict[key(q)];
    if (!d && PAGE[L]) { n = /^(.+) government projects, tenders and ODA$/.exec(q); d = n ? PAGE[L][0] : (n = /^How to sell to the Government of (.+)$/.exec(q)) ? PAGE[L][1] : null; if (d) d = named(n[1], dict, land(L)) ? d.replace("{}", named(n[1], dict, land(L))) : null; }
    return d ? (m[1] || "") + d + (m[3] || "") : null;
  }
  function pick(loc, doc) {
    var p = loc.pathname.split("/").filter(Boolean), q = /[?&](?:l|lang)=([a-z]{2})/.exec(loc.search || ""), i;
    for (i = 0; i < Math.min(2, p.length); i++) if (LANGS.indexOf(p[i]) >= 0) return p[i];
    if (q && LANGS.indexOf(q[1]) >= 0) return q[1];
    var h = (doc.documentElement.lang || "").slice(0, 2); return LANGS.indexOf(h) >= 0 ? h : "";
  }
  function pack(path) { return path.split("/").filter(function (x) { return x && LANGS.indexOf(x) < 0 && !/\.html$/.test(x); }).join("_") || "home"; }

  var SKIP = "script,style,noscript,template,textarea,select,svg,code,pre,.flogo,.sites,figcaption,[hreflang],.langs,[data-wl-skip],.wl-bar";
  function start(win) {
    var doc = win.document, L = pick(win.location, doc), common = Object.create(null), dict = Object.create(common), title0 = null, seen = new WeakSet(), done = [], orig = false, ran = false, bar;
    if (!L) return; try { orig = localStorage.getItem("gv_orig") === "1"; } catch (e) { }
    function put(r) { r.n.nodeValue = r.a + (orig ? r.t : r.x) + r.b; }
    function show() { doc.documentElement.classList.toggle("wl-orig", orig); done.forEach(put); tab(); if (bar) bar.lastChild.textContent = orig ? T[L].off : T[L].on; }
    function addBar(e) {
      if (bar) return; bar = doc.createElement("p"); bar.className = "wl-bar"; bar.appendChild(doc.createTextNode(T[L].bar + " "));
      var b = doc.createElement("button"); b.type = "button"; b.addEventListener("click", function () { orig = !orig; try { localStorage.setItem("gv_orig", orig ? "1" : "0"); } catch (x) { } show(); }); bar.appendChild(b);
      var s = doc.createElement("style"); s.textContent = ".wl-bar{grid-column:1/-1;flex:0 0 100%;margin:10px 0 14px;font-size:14px;line-height:1.6;color:inherit}.wl-bar button{all:unset;cursor:pointer;text-decoration:underline;text-underline-offset:3px;font-weight:700;padding:6px 2px}.wl-bar button:focus-visible{outline:2px solid currentColor;outline-offset:2px}html:not(.wl-orig) .tdo{display:none}"; doc.head.appendChild(s);
      var sec = e.closest("section:not(.chero),.gl-news,article,main") || doc.body, h = sec.querySelector("h1,h2,h3,.gl-k"); if (h && !h.closest("a,li,summary")) h.after(bar); else sec.prepend(bar); show();
    }
    function scan(top) {
      var w = doc.createTreeWalker(top, 4), n, e, t, r;
      if (top.nodeType === 3) n = top; else n = w.nextNode();
      for (; n; n = top.nodeType === 3 ? null : w.nextNode()) {
        if (seen.has(n)) continue; e = n.parentElement; t = n.nodeValue.replace(/\s+/g, " ").trim(); if (!e || t.length < 2 || e.closest(SKIP)) continue;
        var k = e.closest(".tdo") ? null : kind(e); r = render(t, L, dict, k); if (!r || r.x === t) continue;
        if (k === "o" && r.how === "wait") { var row = e.closest("li"); if (row && row.hasAttribute("data-wl-o")) r.x = ""; else if (row) row.setAttribute("data-wl-o", ""); } // 한 줄에 같은 안내를 두 번 쓰지 않는다
        seen.add(n); r = { n: n, t: t, x: r.x, how: r.how, k: k, a: /^\s/.test(n.nodeValue) ? " " : "", b: /\s$/.test(n.nodeValue) ? " " : "" }; done.push(r); put(r); if (k != null && r.how !== "part") addBar(e);
      }
    }
    function tab() { if (title0 === null) title0 = doc.title; var h = orig ? null : title(title0, L, dict); doc.title = h || title0; }      // 처음 탭 제목을 간직해 원문 보기와 번역 보기를 오갈 수 있게 한다
    function run() {
      ran = true; tab();
      scan(doc.body);
      new MutationObserver(function (l) { l.forEach(function (m) { [].forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1 || n.nodeType === 3) scan(n); }); }); }).observe(doc.body, { childList: true, subtree: true });
    }
    function get(u, into) { return fetch(u, { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { var m = j.m || {}; Object.keys(m).forEach(function (k) { if (typeof m[k] === "string") into[k] = m[k]; }); }).catch(function () { }); }      // 같은 글이 두 번역본에 있으면 이 쪽의 번역본이 이긴다. 도착 순서와 무관하다
    var late = new Promise(function (ok) { setTimeout(ok, 2500); });
    var ready = Promise.all([get(BASE + L + "/_common.json", common), get(BASE + L + "/" + encodeURIComponent(pack(win.location.pathname)) + ".json", dict)]);
    // 번역본이 늦게 오면 안내 제목을 먼저 보이고, 도착하면 번역본으로 바꾼다
    Promise.race([ready, late]).then(function () { if (doc.body) run(); else doc.addEventListener("DOMContentLoaded", run); });
    ready.then(function () { done.forEach(function (r) { var y = r.how === "wait" && render(r.t, L, dict, r.k); if (y && y.how === "tr") { r.x = y.x; r.how = "tr"; put(r); } }); if (ran) { tab(); scan(doc.body); } });      // 늦게 온 번역본은 아직 바꾸지 않은 일반 글과 탭 제목에도 쓴다
    win.WMMLang = { lang: L, list: done };
  }
  return { start: start, key: key, foreign: foreign, render: render, title: title, type: type, pick: pick, pack: pack, T: T };
});
