/* GOV RADAR: never advertise yesterday's tender counts as today's in KST.
   This only controls visible freshness, never alters or republishes source data. */
(function(root) {
  "use strict";
  function kstDay(nowMillis) {
    const ms = nowMillis == null ? Date.now() : Number(nowMillis);
    if (!Number.isFinite(ms)) return null;
    const date = new Date(ms + 9 * 3600 * 1000);
    return Number.isNaN(date.getTime()) ? null : date.toISOString().slice(0, 10);
  }
  function isCurrent(snapshot, nowMillis) {
    if (!snapshot || typeof snapshot !== "object") return false;
    const day = kstDay(nowMillis);
    if (!day || typeof snapshot.date !== "string" || snapshot.date !== day) return false;
    if (typeof snapshot.updated !== "string") return false;
    const sampleTime = Date.parse(snapshot.updated);
    const now = nowMillis == null ? Date.now() : Number(nowMillis);
    if (!Number.isFinite(sampleTime) || !Number.isFinite(now)) return false;
    const age = now - sampleTime;
    return age >= -5 * 60 * 1000 && age <= 36 * 3600 * 1000;
  }
  root.GovRadarTodayFreshness = {kstDay:kstDay, isCurrent:isCurrent};
})(typeof window !== "undefined" ? window : this);
