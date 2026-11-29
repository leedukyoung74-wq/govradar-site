/* 나라 페이지: 오늘 자동 확인한 기본 지표(무료 공개 자료) — /api/cfacts 를 읽어 뉴스 상자 위에 붙인다. */
(function () {
  var box = document.querySelector('[data-newsbox^="c:"]'); if (!box) return;
  var iso = box.getAttribute("data-newsbox").slice(2);
  var L = (document.documentElement.lang || "ko").slice(0, 2);
  var T = {
    ko: ["오늘 자동 확인한 기본 지표", "국가원수", "정부수반", "경제성장률", "소비자물가", "GDP", "인구", "확인", "공개 자료를 매일 자동으로 확인합니다. 지도자 변경 등은 아래 조사 내용보다 이 칸이 먼저 반영될 수 있습니다.", "년", "억 달러", "만 명"],
    en: ["Checked automatically today", "Head of state", "Head of government", "GDP growth", "Inflation", "GDP", "Population", "Checked", "Public data checked automatically every day. Changes such as a new leader may show here before the research below is updated.", "", "bn US$", "m"],
    es: ["Comprobado automáticamente hoy", "Jefe de Estado", "Jefe de Gobierno", "Crecimiento del PIB", "Inflación", "PIB", "Población", "Comprobado", "Datos públicos comprobados a diario. Un cambio de líder puede aparecer aquí antes que en el análisis de abajo.", "", "mil M US$", "M"],
    fr: ["Vérifié automatiquement aujourd’hui", "Chef de l’État", "Chef du gouvernement", "Croissance du PIB", "Inflation", "PIB", "Population", "Vérifié", "Données publiques vérifiées chaque jour. Un changement de dirigeant peut apparaître ici avant l’analyse ci-dessous.", "", "Md US$", "M"],
    ar: ["تم التحقق تلقائيًا اليوم", "رئيس الدولة", "رئيس الحكومة", "نمو الناتج المحلي", "التضخم", "الناتج المحلي", "السكان", "تحقق", "بيانات عامة يتم التحقق منها يوميًا. قد يظهر تغيير القيادة هنا قبل تحديث التحليل أدناه.", "", "مليار دولار", "مليون"],
    vi: ["Tự động kiểm tra hôm nay", "Nguyên thủ quốc gia", "Người đứng đầu chính phủ", "Tăng trưởng GDP", "Lạm phát", "GDP", "Dân số", "Kiểm tra", "Dữ liệu công khai được kiểm tra tự động mỗi ngày. Thay đổi lãnh đạo có thể hiện ở đây trước phần phân tích bên dưới.", "", "tỷ USD", "triệu"],
    id: ["Dicek otomatis hari ini", "Kepala negara", "Kepala pemerintahan", "Pertumbuhan PDB", "Inflasi", "PDB", "Penduduk", "Dicek", "Data publik dicek otomatis setiap hari. Pergantian pemimpin bisa muncul di sini lebih dulu daripada analisis di bawah.", "", "miliar US$", "juta"]
  }[L] || null;
  if (!T) return;
  function e(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function pct(x) { return x ? (Math.round(x.value * 10) / 10) + "% (" + x.year + ")" : ""; }
  fetch("/api/cfacts?iso=" + iso + "&l=" + L).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
    if (!d) return;
    var rows = [];
    if (d.leaders) {
      if (d.leaders.head_of_state.length) rows.push([T[1], d.leaders.head_of_state.join(", ")]);
      if (d.leaders.head_of_government.length && d.leaders.head_of_government.join() !== d.leaders.head_of_state.join()) rows.push([T[2], d.leaders.head_of_government.join(", ")]);
    }
    if (d.growth) rows.push([T[3], pct(d.growth)]);
    if (d.inflation) rows.push([T[4], pct(d.inflation)]);
    if (d.gdp_usd) rows.push([T[5], (L === "ko" ? Math.round(d.gdp_usd.value / 1e8).toLocaleString() + T[10] : (Math.round(d.gdp_usd.value / 1e8) / 10).toLocaleString() + " " + T[10]) + " (" + d.gdp_usd.year + ")"]);
    if (d.population) rows.push([T[6], (L === "ko" ? Math.round(d.population.value / 1e4).toLocaleString() + T[11] : (Math.round(d.population.value / 1e5) / 10).toLocaleString() + " " + T[11]) + " (" + d.population.year + ")"]);
    if (!rows.length) return;
    var when = new Date(d.checked); var stamp = when.toISOString().slice(0, 10);
    var el = document.createElement("section");
    el.className = "cfacts"; el.setAttribute("aria-label", T[0]);
    el.style.cssText = "margin:8px 0 22px;padding:16px 18px;border:1px solid rgba(127,127,127,.28);border-radius:12px";
    el.innerHTML = '<h3 style="margin:0 0 8px;font-size:17px">' + e(T[0]) + ' <small style="font-weight:400;opacity:.7">· ' + e(T[7]) + " " + e(stamp) + '</small></h3><dl style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:6px 18px;margin:0">' +
      rows.map(function (r) { return '<div><dt style="font-size:13px;opacity:.7">' + e(r[0]) + '</dt><dd style="margin:0;font-weight:700">' + e(r[1]) + "</dd></div>"; }).join("") +
      '</dl><p style="margin:8px 0 0;font-size:12.5px;opacity:.7">' + e(T[8]) + ' · <a href="https://www.wikidata.org/" target="_blank" rel="noopener">Wikidata</a> · <a href="https://data.worldbank.org/country/' + iso + '" target="_blank" rel="noopener">World Bank</a></p>';
    box.parentNode.insertBefore(el, box);
  }).catch(function () {});
})();
