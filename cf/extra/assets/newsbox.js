/* GOV RADAR 실시간 뉴스 상자 (2026-11-23) — <div data-newsbox="t:cyber"> / "c:VN" / "tabs:war,cyber,disaster,epidemic,prep">
   /api/news 에서 구글 뉴스 검색 결과의 제목·언론사·시각·링크만 받아 보여 주고 15분마다 새로 받는다. */
(function () {
  var L = (document.documentElement.lang || "ko").slice(0, 2);
  var TX = {
    ko: { war: "전쟁·분쟁", cyber: "사이버 공격", disaster: "자연재해", epidemic: "감염병", prep: "정부 대비 권고", c: "이 나라 최신 뉴스", note: "자동 수집 · 뉴스 검색(구글·빙) 결과의 기사 제목만 보여 줍니다. 내용은 각 언론사 원문을 확인하세요.", at: "마지막 수집", none: "지금 새 기사가 없거나 연결되지 않습니다.", m: "분 전", h: "시간 전", d: "일 전", live: "실시간 뉴스" },
    en: { war: "War & conflict", cyber: "Cyberattacks", disaster: "Natural disasters", epidemic: "Epidemics", prep: "Government advice", c: "Latest news on this country", note: "Collected automatically from news search (Google, Bing) — headlines only. Read the original article for details.", at: "Last fetched", none: "No new articles right now, or the source is unreachable.", m: " min ago", h: " h ago", d: " d ago", live: "Live news" },
    es: { war: "Guerra y conflicto", cyber: "Ciberataques", disaster: "Desastres naturales", epidemic: "Epidemias", prep: "Consejos del gobierno", c: "Últimas noticias del país", note: "Recogido automáticamente de Google Noticias — solo titulares.", at: "Actualizado", none: "Sin artículos nuevos ahora.", m: " min", h: " h", d: " d", live: "Noticias en vivo" },
    fr: { war: "Guerre et conflits", cyber: "Cyberattaques", disaster: "Catastrophes", epidemic: "Épidémies", prep: "Conseils des États", c: "Dernières nouvelles du pays", note: "Collecté automatiquement depuis Google Actualités — titres seulement.", at: "Mis à jour", none: "Aucun nouvel article pour l'instant.", m: " min", h: " h", d: " j", live: "Actualités en direct" },
    ar: { war: "الحرب والنزاعات", cyber: "الهجمات السيبرانية", disaster: "الكوارث الطبيعية", epidemic: "الأوبئة", prep: "إرشادات الحكومات", c: "آخر أخبار هذا البلد", note: "تُجمع تلقائيًا من أخبار Google — العناوين فقط.", at: "آخر تحديث", none: "لا توجد مقالات جديدة الآن.", m: " د", h: " س", d: " ي", live: "أخبار مباشرة" },
    vi: { war: "Chiến tranh", cyber: "Tấn công mạng", disaster: "Thiên tai", epidemic: "Dịch bệnh", prep: "Khuyến cáo chính phủ", c: "Tin mới về quốc gia này", note: "Tự động thu thập từ Google News — chỉ tiêu đề.", at: "Cập nhật", none: "Chưa có bài mới.", m: " phút", h: " giờ", d: " ngày", live: "Tin trực tiếp" },
    id: { war: "Perang & konflik", cyber: "Serangan siber", disaster: "Bencana alam", epidemic: "Wabah", prep: "Imbauan pemerintah", c: "Berita terbaru negara ini", note: "Dikumpulkan otomatis dari Google Berita — judul saja.", at: "Diperbarui", none: "Belum ada artikel baru.", m: " mnt", h: " jam", d: " hr", live: "Berita langsung" }
  };
  var T = TX[L] || TX.en;
  /* Public reference directory: update only the existing newsroom navigation.
     No claim of live publisher collection or independent fact checking. */
  var REF = {
    ko:["국가별 언론·뉴스 원문","보완 뉴스·공식 발표 출처","등록 언론사","발행사 링크이며 실시간 수집·기사 정확성·편집 독립성은 별도 검증이 필요합니다.","보완 참고 출처로, 국내 독립 언론사 수에는 포함하지 않습니다.","자동 뉴스 검색 제목이며 사실 검증 결과가 아닙니다."],
    en:["Original national news publishers","Supplemental news and official references","Recorded publishers","Publisher links; live collection, article accuracy and editorial independence are not verified.","Supplemental references; not counted as domestic independent publishers.","Search headlines, not independently fact-checked."],
    es:["Medios de noticias originales","Fuentes complementarias","Medios registrados","Enlaces de medios; sin verificación de la recopilación en directo, exactitud ni independencia editorial.","Referencias complementarias, no medios nacionales independientes.","Titulares de búsqueda, no verificados."],
    fr:["Médias d’origine","Sources complémentaires","Médias enregistrés","Liens vers les médias ; collecte en direct, exactitude et indépendance non vérifiées.","Références complémentaires, non comptées comme médias nationaux indépendants.","Titres de recherche, non vérifiés."],
    ar:["مصادر الأخبار الأصلية","مصادر تكميلية","الناشرون المسجلون","روابط الناشرين؛ لم يتم التحقق من الجمع المباشر أو الدقة أو الاستقلال التحريري.","مراجع إضافية لا تُحتسب ضمن الناشرين المحليين المستقلين.","عناوين بحث لم يتم التحقق من حقائقها."],
    vi:["Nguồn tin gốc","Nguồn bổ sung","Nguồn đã ghi nhận","Liên kết nhà xuất bản; chưa xác minh thu thập trực tiếp, độ chính xác hay tính độc lập.","Nguồn bổ sung, không tính là báo chí độc lập trong nước.","Tiêu đề tìm kiếm, chưa kiểm chứng."],
    id:["Sumber berita asli","Sumber tambahan","Penerbit tercatat","Tautan penerbit; pengumpulan langsung, akurasi, dan independensi belum diverifikasi.","Referensi tambahan, tidak dihitung sebagai penerbit domestik independen.","Judul hasil pencarian, belum diperiksa faktanya."]
  };
  var R = REF[L] || REF.en;
  var TYPE = {
    ko:{state_news_agency:"국영통신",public_broadcaster:"공영방송",news_agency:"통신사",broadcaster:"방송사",newspaper:"신문",news_site:"뉴스 사이트",nonprofit_newsroom:"비영리 언론",regional_publisher_candidate:"지역 언론 후보",external_country_specialist:"해외 전문 언론",diaspora_specialist:"해외 교민 전문 보도",official_statement:"공식 발표",aggregator_not_independent:"뉴스 집계 · 독립 검증 아님",publisher_identity_only:"발행사 정보만 확인",regional_external_publisher:"외부 지역 전문 언론",regional_news_association:"언론 협회",country_focused_unverified_publisher:"국가 전문 보도 후보"},
    en:{state_news_agency:"State news agency",public_broadcaster:"Public broadcaster",news_agency:"News agency",broadcaster:"Broadcaster",newspaper:"Newspaper",news_site:"News website",nonprofit_newsroom:"Nonprofit newsroom",regional_publisher_candidate:"Regional publisher candidate",external_country_specialist:"External country specialist",diaspora_specialist:"Diaspora specialist",official_statement:"Official statement",aggregator_not_independent:"Aggregator, not independent",publisher_identity_only:"Publisher identity only",regional_external_publisher:"External regional publisher",regional_news_association:"News association",country_focused_unverified_publisher:"Country-focused candidate"}
  };
  function httpsURL(raw) { try { var u=new URL(raw); return u.protocol==="https:" && !u.username && !u.password && (!u.port || u.port==="443") ? u.href : ""; } catch(e) {return "";} }
  function references(el, code) {
    if (!/^[A-Z]{2}(?:-[A-Z0-9]{2,6})?$/.test(code) || el.hasAttribute("data-ref-loaded")) return;
    el.setAttribute("data-ref-loaded","1");
    fetch("/data/news-reference-directory.json", {credentials:"same-origin"}).then(function(r){if(!r.ok)throw Error("directory");return r.json();}).then(function(doc){
      if(doc.schema!==1 || doc.status!=="REFERENCE_LINKS_NOT_FACT_CHECKED" || !doc.countries || !Object.prototype.hasOwnProperty.call(doc.countries,code))return;
      var row=doc.countries[code]; if(!row || !Array.isArray(row.publishers) || !Array.isArray(row.supplemental))return;
      function card(x){if(!x || typeof x.name!=="string")return null; var href=httpsURL(x.url);if(!href)return null;
        var a=document.createElement("a");a.className="card";a.href=href;a.target="_blank";a.rel="noopener noreferrer nofollow";
        var b=document.createElement("b");b.textContent=(L==="ko" && x.ko)||x.name;a.appendChild(b);
        var n=document.createElement("p");n.className="note";n.textContent=(TYPE[L]||TYPE.en)[x.type]||TYPE.en[x.type]||String(x.type||"");a.appendChild(n);return a;}
      function section(id,title,description,rows,existing){
        var valid=rows.map(card).filter(Boolean);if(valid.length!==rows.length)return;
        var sec=existing||document.createElement("section");
        if(!existing){sec.id=id;sec.className="sec";var h=document.createElement("h2");h.textContent=title;sec.appendChild(h);}
        var note=sec.querySelector("p.note");if(!note){note=document.createElement("p");note.className="note";sec.appendChild(note);}note.textContent=description;
        var cards=sec.querySelector(".cards");if(!cards){cards=document.createElement("div");cards.className="cards";sec.appendChild(cards);}cards.replaceChildren.apply(cards,valid);
        if(!existing)el.parentNode.insertBefore(sec,el.nextSibling);
      }
      var old=document.getElementById("country-news-sources");
      if(row.kind==="country" && old) section("country-news-sources",R[0],R[2]+" "+row.publishers.length+"/3. "+R[3],row.publishers,old);
      if(row.kind==="region" && !document.getElementById("region-news-reference-sources"))section("region-news-reference-sources",R[0],R[2]+" "+row.publishers.length+"/3. "+R[3],row.publishers,null);
      var supplement=document.getElementById("supplemental-news-sources");
      if(row.supplemental.length) section("supplemental-news-sources",R[1],R[4],row.supplemental,supplement);
    }).catch(function(){ /* keep last static directory; never show a false success */ });
  }

  function e(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function ago(d) { var m = Math.max(1, Math.round((Date.now() - d) / 60000)); return m < 60 ? m + T.m : m < 2880 ? Math.round(m / 60) + T.h : Math.round(m / 1440) + T.d; }
  var css = ".nbx{font-size:15px}.nbx .nbt{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}.nbx .nbt button{font:inherit;font-size:14px;font-weight:700;border:1px solid currentColor;background:transparent;color:inherit;opacity:.6;border-radius:999px;padding:6px 13px;cursor:pointer}.nbx .nbt button[aria-pressed=true]{opacity:1;background:#0B1526;color:#fff;border-color:#0B1526}.nbx.dark .nbt button[aria-pressed=true]{background:#fff;color:#0B1526;border-color:#fff}" +
    ".nbx ul{list-style:none;margin:0;padding:0;border-top:1px solid rgba(127,140,160,.3)}.nbx li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;padding:11px 2px;border-bottom:1px solid rgba(127,140,160,.25)}.nbx li a{color:inherit;text-decoration:none;font-weight:700;line-height:1.45}.nbx li a:hover{text-decoration:underline}.nbx li span{font-size:13px;opacity:.65;white-space:nowrap}.nbx li small{grid-column:1/-1;font-size:13px;opacity:.65;margin-top:-2px}.nbx .nbn{font-size:12.5px;opacity:.65;margin:10px 0 0}.nbx .nbh{display:flex;align-items:center;gap:8px;font-weight:700;font-size:17px;margin:0 0 10px}.nbx .nbh i{width:8px;height:8px;border-radius:50%;background:#FF3B4E;box-shadow:0 0 8px #FF3B4E;animation:nbb 1.2s infinite}@keyframes nbb{50%{opacity:.3}}" +
    "@media(max-width:600px){.nbx li{grid-template-columns:1fr}.nbx li span{white-space:normal}}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  function box(el) {
    if (el.getAttribute("data-nbok")) return; el.setAttribute("data-nbok", "1");
    var spec = el.getAttribute("data-newsbox") || "", dark = el.hasAttribute("data-dark"), tabs = null, cur;
    el.classList.add("nbx"); if (dark) el.classList.add("dark");
    if (spec.indexOf("tabs:") === 0) { tabs = spec.slice(5).split(","); cur = "t:" + tabs[0]; } else cur = spec;
    var head = el.getAttribute("data-title") || (cur.indexOf("c:") === 0 ? T.c : tabs ? T.live : T[cur.slice(2)] || T.live);
    el.innerHTML = (el.hasAttribute("data-nohead") ? "" : '<p class="nbh"><i></i>' + e(head) + '</p>') + (tabs ? '<div class="nbt">' + tabs.map(function (k, i) { return '<button type="button" data-k="' + k + '" aria-pressed="' + (i === 0) + '">' + e(T[k] || k) + '</button>'; }).join("") + '</div>' : "") + '<ul></ul><p class="nbn"></p>';
    var ul = el.querySelector("ul"), nb = el.querySelector(".nbn");
    var requestSerial = 0;
    var unavailable = {ko:"표시할 적격 뉴스가 없거나 수집 연결을 확인하지 못했습니다.",en:"No eligible headlines, or collection could not be confirmed.",es:"No hay titulares válidos o no se pudo confirmar la recopilación.",fr:"Aucun titre admissible ou collecte non confirmée.",ar:"لا توجد عناوين مؤهلة أو تعذر تأكيد الجمع.",vi:"Không có tiêu đề phù hợp hoặc chưa xác nhận được việc thu thập.",id:"Tidak ada judul yang memenuhi syarat atau pengumpulan belum dapat dikonfirmasi."}[L] || "No eligible headlines, or collection could not be confirmed.";
    function load() {
      var serial = ++requestSerial, selected = cur;
      var q = selected.indexOf("c:") === 0 ? "c=" + encodeURIComponent(selected.slice(2)) : "t=" + encodeURIComponent(selected.slice(2));
      function fail() {
        if (serial !== requestSerial) return;
        ul.innerHTML = '<li><small>' + e(unavailable) + '</small></li>';
        nb.textContent = T.note + " " + R[5];
      }
      ul.innerHTML = '<li><small>…</small></li>';
      nb.textContent = T.note + " " + R[5];
      fetch("/api/news?" + q + "&l=" + encodeURIComponent(L)).then(function (r) {
        if (!r.ok) throw Error("news response");
        return r.json();
      }).then(function (j) {
        if (serial !== requestSerial) return;
        if (!j || j.ok !== true || j.verification !== "SEARCH_HEADLINES_NOT_FACT_CHECKED" || !Array.isArray(j.items)) { fail(); return; }
        var now = Date.now(), cutoff = now - (selected.indexOf("c:") === 0 ? 7 : 3) * 86400000;
        var it = j.items.filter(function(x){return x && typeof x.t === "string" && x.t.trim() && httpsURL(x.u) && Number.isFinite(x.d) && x.d > cutoff && x.d <= now+300000;}).slice(0, +(el.getAttribute("data-n") || 12));
        if (!it.length) { fail(); return; }
        ul.innerHTML = it.map(function (x) { return '<li><a href="' + e(httpsURL(x.u)) + '" target="_blank" rel="noopener noreferrer">' + e(x.t) + '</a><span>' + e(x.s) + " · " + ago(x.d) + '</span></li>'; }).join("");
        var stamp = Date.parse(j.at);
        nb.textContent = T.note + " " + R[5] + (Number.isFinite(stamp) && stamp > 0 && stamp <= now + 300000 ? " " + T.at + " " + new Date(stamp).toLocaleString(L) : "");
      }).catch(fail);
    }
    if (tabs) el.querySelector(".nbt").addEventListener("click", function (ev) { var b = ev.target.closest("button"); if (!b) return; cur = "t:" + b.dataset.k; el.querySelectorAll(".nbt button").forEach(function (x) { x.setAttribute("aria-pressed", x === b); }); load(); });
    if (spec.indexOf("c:")===0) references(el,spec.slice(2));
    load(); setInterval(load, 900000);
  }
  function go() { document.querySelectorAll("[data-newsbox]").forEach(box); }
  window.NEWSBOX = box; addEventListener("load", go);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", go); else go();
})();
