/* GOV RADAR: read-only review list for uncertain World Bank submission clocks.
   Never counted as an open, new or urgent opportunity. No account actions. */
(function(root) {
  "use strict";
  const copy = {
    ko: {title:"입찰 마감시간 확인 필요",detail:"발주국 현지 마감시각의 시간대가 명시되지 않아 현재 접수 가능한 공고로 분류하지 않았습니다. 제출 전 발주기관 원문에서 연장·취소·현지시각을 확인하세요.",source:"세계은행 원문 확인",deadline:"표시된 마감일",more:"전체 검증 대기 공고"},
    en: {title:"Tender deadline needs verification",detail:"The borrower-local deadline has no UTC offset. These notices are not classified as open opportunities. Check the official notice for local time, extensions and cancellations before bidding.",source:"Check World Bank notice",deadline:"Listed deadline",more:"All notices awaiting verification"},
    es: {title:"Plazo de licitación pendiente de verificación",detail:"El plazo local no indica el huso horario. Estos avisos no se clasifican como licitaciones abiertas. Compruebe la hora local, las prórrogas y las cancelaciones en el aviso oficial.",source:"Ver aviso del Banco Mundial",deadline:"Fecha límite indicada",more:"Todos los avisos pendientes"},
    fr: {title:"Date limite de l'appel d'offres à vérifier",detail:"L'échéance locale ne précise pas le fuseau horaire. Ces avis ne sont pas classés parmi les appels d'offres ouverts. Vérifiez l'avis officiel, les prolongations et les annulations.",source:"Voir l'avis de la Banque mondiale",deadline:"Date limite indiquée",more:"Tous les avis à vérifier"},
    ar: {title:"موعد العطاء بحاجة إلى تحقق",detail:"لم تُذكر المنطقة الزمنية للموعد النهائي المحلي. هذه الإعلانات ليست مصنفة كعطاءات مفتوحة. تحقق من التوقيت المحلي والتمديدات والإلغاءات في الإعلان الرسمي قبل التقديم.",source:"مراجعة إعلان البنك الدولي",deadline:"الموعد النهائي المنشور",more:"جميع الإعلانات قيد التحقق"},
    vi: {title:"Cần xác minh thời hạn đấu thầu",detail:"Thời hạn theo giờ địa phương chưa có múi giờ UTC. Các thông báo này không được phân loại là gói thầu đang mở. Hãy kiểm tra giờ địa phương, gia hạn và hủy bỏ trong thông báo chính thức.",source:"Xem thông báo của Ngân hàng Thế giới",deadline:"Hạn chót được công bố",more:"Tất cả thông báo cần xác minh"},
    id: {title:"Tenggat tender perlu diverifikasi",detail:"Tenggat waktu lokal belum mencantumkan zona waktu UTC. Pengumuman ini tidak diklasifikasikan sebagai tender yang masih terbuka. Periksa waktu lokal, perpanjangan, dan pembatalan pada pengumuman resmi.",source:"Lihat pengumuman Bank Dunia",deadline:"Tenggat yang tercantum",more:"Semua pengumuman yang perlu diverifikasi"}
  };
  function safeWorldBank(url) {
    try {
      const parsed = new URL(String(url || ""), root.location ? root.location.href : "https://radar.wmm-hoa.com");
      return parsed.protocol === "https:" && parsed.hostname === "projects.worldbank.org" ? parsed.href : null;
    } catch (_err) { return null; }
  }
  function el(name, cls, text) {
    const node = document.createElement(name);
    if (cls) node.className = cls;
    if (text != null) node.textContent = String(text);
    return node;
  }
  function render(openList, snapshot, lang) {
    if (!openList || !openList.parentNode || !snapshot || !Array.isArray(snapshot.deadline_review)) return 0;
    const existing = openList.parentNode.querySelector(".tender-review[role=region]");
    if (existing) existing.remove();
    const rows = snapshot.deadline_review.filter(function(item) {
      return item && item.source === "World Bank" && item.deadline_zone_unverified === true &&
        item.open_status === "LOCAL_DEADLINE_REVIEW";
    });
    if (!rows.length) return 0; // Old/absent feeds must not suggest a made-up zero count.
    const words = copy[lang] || copy.en;
    const region = el("section", "tender-review");
    region.setAttribute("role", "region");
    const disclosure = el("details", "tender-review-details");
    const heading = el("summary", "tender-review-heading", words.title + " (" + rows.length + ")");
    disclosure.appendChild(heading);
    disclosure.appendChild(el("p", "tender-review-note", words.detail));
    const list = el("ol", "tender-review-list");
    rows.forEach(function(item) {
      const li = el("li", "tender-review-item");
      li.appendChild(el("strong", "tender-review-name", item.title || item.iso || "—"));
      li.appendChild(el("span", "tender-review-date", words.deadline + ": " + (item.deadline_at || item.deadline || "—")));
      const verifiedLink = safeWorldBank(item.url);
      if (verifiedLink) {
        const link = el("a", "tender-review-link", words.source);
        link.href = verifiedLink;
        link.target = "_blank";
        link.rel = "noopener noreferrer nofollow";
        li.appendChild(link);
      }
      list.appendChild(li);
    });
    disclosure.appendChild(list);
    region.appendChild(disclosure);
    openList.insertAdjacentElement("afterend", region);
    return rows.length;
  }
  root.GovRadarTenderDeadlineReview = {render:render};
})(typeof window !== "undefined" ? window : this);
