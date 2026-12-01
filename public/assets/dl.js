/* GOV RADAR deadline helper — one rule for every tender list on the site.
   deadline_at with a time and offset (e.g. 2026-11-27T17:00:00Z, 2026-11-23T09:00:00+02:00) is compared with the
   real current time; a notice disappears the minute it closes. A date with no time is kept until that date has ended
   everywhere (23:59:59 at UTC-12) and is labelled "time not given — check the notice", never "open for bids".
   Tested by tests/test_deadline.py (node). */
var GRDL = window.GRDL || (function () {
  var T = {
    ko: ["마감", "시각 미확인 · 원문 확인", "내 시간", "마감됨", "시간 남음", "분 남음", "마감일 미확인 · 원문 확인", "검증 지연 · 마지막 확인", "원문 확인"],
    en: ["closes", "time not given · check the notice", "your time", "closed", "h left", "min left", "deadline unknown · check the notice", "verification delayed · last checked", "check the notice"],
    es: ["cierre", "hora no indicada · ver el aviso", "su hora", "cerrado", "h restantes", "min restantes", "fecha de cierre desconocida · ver el aviso", "verificación pendiente · última comprobación", "ver el aviso"],
    fr: ["clôture", "heure non indiquée · voir l'avis", "votre heure", "clos", "h restantes", "min restantes", "date limite inconnue · voir l'avis", "vérification en attente · dernier contrôle", "voir l'avis"],
    ar: ["الإغلاق", "الوقت غير محدد · راجع الإعلان", "توقيتك", "مغلق", "ساعة متبقية", "دقيقة متبقية", "موعد الإغلاق غير معروف · راجع الإعلان", "التحقق متأخر · آخر تحقق", "راجع الإعلان"],
    vi: ["đóng", "chưa rõ giờ · xem thông báo", "giờ của bạn", "đã đóng", "giờ còn lại", "phút còn lại", "chưa rõ hạn chót · xem thông báo", "xác minh bị chậm · kiểm tra lần cuối", "xem thông báo"],
    id: ["tutup", "jam tidak disebut · cek pengumuman", "waktu Anda", "ditutup", "jam lagi", "menit lagi", "batas waktu tidak diketahui · cek pengumuman", "verifikasi tertunda · terakhir dicek", "cek pengumuman"]
  };
  var RX = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?)?(Z|[+-]\d{2}:?\d{2})?$/;
  // Same strict calendar and clock validation as tools/deadline.py.
  var UNK = { state: "unknown", timed: false, ms: null, open: false, date: "", src: "", left: null };
  function info(at, d, now) {
    now = now == null ? Date.now() : now;
    var m = RX.exec(String(at || d || "").trim());
    if (!m || m[1].slice(0,4) === "0000") return UNK;
    var noon = Date.parse(m[1] + "T12:00:00Z");
    if (!Number.isFinite(noon) || new Date(noon).toISOString().slice(0,10) !== m[1]) return UNK;
    if (m[2] != null && (+m[2] > 23 || +m[3] > 59 || +(m[4] || 0) > 59)) return UNK;
    var z = m[6], off = "-12:00";
    if (z === "Z") off = "+00:00";
    else if (z) {
      if (+z.slice(1,3) > 23 || +z.slice(-2) > 59) return UNK;
      off = z.length === 5 ? z.slice(0,3) + ":" + z.slice(3) : z;
    }
    var timed = m[2] != null && !!z;
    var clock = timed ? m[2]+":"+m[3]+":"+(m[4] || "00") : "23:59:59";
    // Preserve minute-only dates and fractional seconds without inventing a timezone.
    if (timed && m[5]) clock += "." + (m[5]+"000").slice(0,3);
    var ms = Date.parse(m[1]+"T"+clock+off);
    if (!Number.isFinite(ms)) return UNK;
    return { state: now >= ms ? "closed" : (timed ? "open" : "date_only"), timed: timed, ms: ms, open: now < ms, date: m[1], src: timed ? m[1]+" "+m[2]+":"+m[3]+" (UTC"+off+")" : m[1], left: ms-now };
  }
  function days(i) { return i.left == null ? null : Math.floor(i.left / 864e5); }
  function mine(i, L) {
    if (!i.timed) return "";
    try { return new Intl.DateTimeFormat(L === "ar" ? "ar-u-nu-latn" : L, { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZoneName: "short" }).format(i.ms); }
    catch (e) { return ""; }
  }
  function label(i, L, stale) {
    var t = T[L] || T.en;
    if (i.state === "unknown") return t[6];
    if (stale) return /^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(String(stale))
      ? t[7] + " " + String(stale).replace("T", " ").slice(0, 16) + " UTC · " + t[8]
      : t[7].split(" · ")[0] + " · " + t[8];   // never checked since it went stale: no time shown, no first-seen date
    if (!i.open) return t[3];
    var s = t[0] + " " + i.src;
    if (!i.timed) return s + " · " + t[1];
    var m = mine(i, L); if (m) s += " · " + t[2] + " " + m;
    if (i.left < 864e5) s += " · " + (i.left < 36e5 ? Math.max(1, Math.round(i.left / 6e4)) + t[5] : Math.floor(i.left / 36e5) + t[4]);
    return s;
  }
  // Re-check every row on the page every 30 s (and when the tab comes back): a row whose deadline has passed is
  // removed while the page stays open; labels (hours/minutes left) refresh. Rows carry data-at / data-dl / data-stale.
  function sweep(root, L) {
    (root || document).querySelectorAll("[data-gr]").forEach(function (li) {
      var i = info(li.dataset.at, li.dataset.dl);
      if (i.state === "closed") { li.remove(); return; }
      var g = li.querySelector(".grl"); if (g) g.textContent = label(i, L, li.dataset.stale);
    });
  }
  var started = false;
  function watch(L) {
    sweep(document, L); if (started) return; started = true;
    setInterval(function () { sweep(document, L); }, 30000);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) sweep(document, L); });
  }
  return { info: info, days: days, label: label, mine: mine, sweep: sweep, watch: watch, T: T };
})();
if (typeof window !== "undefined") window.GRDL = GRDL;
