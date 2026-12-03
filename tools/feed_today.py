#!/usr/bin/env python3
"""Home "today's changes" — no AI. Reads the feeds this run just wrote and writes one small file,
data_branch/feeds/today.json, so the home page needs a single request:
new tenders first seen today, tenders closing within 2 days, newest official hazard alerts (48 h),
and the state of every data source. Nothing here is estimated: every number is a count of items in the feeds."""
import datetime as dt, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadline import is_listed_open as is_open, state as DLs
from reporting_clock import reporting_day
from optional_collector_health import collection_clock, PROVIDER_FEEDS, MAX_COLLECTION_AGE_SECONDS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data_branch")
NOW = dt.datetime.now(dt.timezone.utc)
USGS_FAST_MAX_AGE_SECONDS = 120 * 60

def load(p):
    try:
        with open(os.path.join(D, p), encoding="utf8") as fp:
            return json.load(fp)
    except Exception:
        return {}

def slim(x):
    n = x.get("n") or {}
    return {"t": (x.get("title") or "")[:140], "iso": x.get("iso", ""), "n": {k: n.get(k, "") for k in ("ko", "en", "es", "fr", "ar", "vi", "id")} if n else {},
            "dl": x.get("deadline", ""), "dla": x.get("deadline_at", ""), "url": x.get("url", ""), "src": x.get("source", ""), "sec": list(x.get("sec") or [])[:2]}

def num(v):
    try: return float(v or 0)
    except Exception: return 0.0

def iso_date(v):
    """'2026-11-13', '2026-Nov-21 04:10' or '2026-11-13T..' -> '2026-11-13' ('' if unreadable)"""
    v = str(v or "")[:11]
    for f, n in (("%Y-%m-%d", 10), ("%Y-%b-%d", 11)):
        try: return dt.datetime.strptime(v[:n], f).date().isoformat()
        except ValueError: pass
    return ""

def public_source_state(name, record):
    """Public coverage label, not merely whether the provider HTTP call succeeded.

    Preserve raw ingestion status separately. Historical samples are not current
    opportunities, and bounded US pagination is not comprehensive US coverage.
    """
    raw = str(record.get("state") or "UNKNOWN")
    if raw in ("SUCCESS", "EMPTY_SUCCESS", "PARTIAL"):
        if (name == "DAPA (Korea)" and
                record.get("data_freshness") == "HISTORICAL_SAMPLE" and
                record.get("date_filter_verified") is False and
                record.get("kept", 0) in (0, "0")):
            return "HISTORICAL_ONLY"
        if (name == "SAM.gov (US)" and
                (record.get("coverage_partial") is True or
                 record.get("coverage") == "BOUNDED_PAGES_NOT_ALL_US_NOTICES")):
            return "PARTIAL"
    return raw


def is_urgent_for_report(x, report_date):
    """Derive today's KST urgency; stored snapshot urgent is an as-of flag.

    A past snapshot may legitimately contain yesterday's D-0 urgent and may
    omit today's newly reached D-2 notices. Neither may be copied into today's
    customer-facing counter. Exclude stale/partially verified notices.
    """
    if x.get("stale") or x.get("verify") == "partial":
        return False
    try:
        remaining = (dt.date.fromisoformat(str(x.get("deadline") or "")[:10])
                     - report_date).days
    except (ValueError, TypeError):
        return False
    return 0 <= remaining <= 2


def tender_snapshot(data):
    """Missing/corrupt input is not a successful zero-opportunity collection."""
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("tender snapshot missing or invalid")
    items = data["items"]
    if any(not isinstance(row, dict) for row in items):
        raise ValueError("invalid tender row")
    count = data.get("count")
    if ("count" in data and (type(count) is not int or count != len(items))) or (not items and count != 0):
        raise ValueError("tender snapshot count mismatch or unverified empty snapshot")
    stamp = data.get("updated")
    age = None
    if isinstance(stamp, str):
        try:
            ts = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if ts.tzinfo is not None and ts <= NOW:
                age = int((NOW-ts).total_seconds())
        except (ValueError, OverflowError):
            pass
    return items, {"source_updated": stamp if isinstance(stamp,str) else None,
                   "age_seconds": age, "source_count": len(items),
                   "freshness": "UNKNOWN" if age is None else "AGE_REPORTED"}


def hazard_source_age(record):
    """Official collector writes last_ok in KST, unlike UTC event dates."""
    if not isinstance(record, dict) or not isinstance(record.get("last_ok"), str):
        return None
    try:
        stamp = dt.datetime.fromisoformat(record["last_ok"].replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=dt.timezone(dt.timedelta(hours=9)))
        if stamp > NOW:
            return None
        return int((NOW-stamp).total_seconds())
    except (ValueError, OverflowError):
        return None


def recent_hazard_alerts(off):
    """Date-level recent observations, not a real-time emergency warning feed."""
    sources, items = off.get("sources") or {}, off.get("items") or {}
    cut = (NOW - dt.timedelta(hours=48)).date().isoformat()
    end = NOW.date().isoformat()
    out = []
    excluded = 0
    for name, rows in items.items():
        if not isinstance(rows, list):
            raise ValueError("invalid hazard rows")
        status = sources.get(name)
        age = hazard_source_age(status)
        # Close-approach predictions are not observed disaster warnings.
        eligible = (name != "cneos" and isinstance(status, dict) and status.get("ok") is True
                    and age is not None and age <= (USGS_FAST_MAX_AGE_SECONDS if name == "usgs" else MAX_COLLECTION_AGE_SECONDS))
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("invalid hazard row")
            date = iso_date(row.get("date"))
            if not date or not cut <= date <= end:
                continue
            if not eligible:
                excluded += 1
                continue
            entry = dict(row, date=date)
            # A legacy USGS tsunami flag is not an official tsunami warning.
            if name == "usgs" and entry.get("k") == "tsunami":
                entry["k"] = "quake"
                entry["tsu_flag_review"] = True
            out.append(entry)
    return sorted(out, key=lambda row: row["date"], reverse=True), excluded


def source_public_health(record, group):
    """Never equate a prior ok flag with a current successful collection."""
    record = record if isinstance(record, dict) else {}
    clock = collection_clock(record, group, NOW)
    flag = record.get("ok")
    ingestion = "SUCCESS" if flag is True else "ERROR" if flag is False else "UNKNOWN"
    state = ingestion
    if ingestion == "SUCCESS" and clock["status"] != "WITHIN_AGE_LIMIT":
        state = "PARTIAL" if clock["status"] == "STALE" else "UNKNOWN"
    return {"state": state, "ingestion_state": ingestion,
            "collection_clock": clock["status"],
            "last_success_utc": clock["last_success_utc"],
            "last_success_age_seconds": clock["age_seconds"],
            "collection_clock_max_age_seconds": MAX_COLLECTION_AGE_SECONDS,
            "event_freshness_verified": False}


def usgs_fast_health(official_document):
    """Fast poll heartbeat is an attempt clock, never proof of success."""
    doc = official_document if isinstance(official_document, dict) else {}
    sources = doc.get("sources")
    usgs = sources.get("usgs") if isinstance(sources, dict) else None
    usgs = usgs if isinstance(usgs, dict) else {}
    checked = doc.get("usgs_fast_checked")
    attempt_age = hazard_source_age({"last_ok": checked})
    success_age = hazard_source_age(usgs)
    if usgs.get("ok") is False:
        status = "ERROR"
    elif attempt_age is None or success_age is None or usgs.get("ok") is not True:
        status = "UNKNOWN"
    elif max(attempt_age, success_age) > USGS_FAST_MAX_AGE_SECONDS:
        status = "STALE"
    else:
        status = "WITHIN_AGE_LIMIT"
    return {"status": status, "last_attempt": checked if attempt_age is not None else None,
            "attempt_age_seconds": attempt_age, "success_age_seconds": success_age,
            "max_age_seconds": USGS_FAST_MAX_AGE_SECONDS,
            "live_warning_verified": False}


def grouped_public_health(document, group):
    _, parent, expected = PROVIDER_FEEDS[group]
    rows = document.get(parent) if isinstance(document, dict) else None
    rows = rows if isinstance(rows, dict) else {}
    providers = {key: source_public_health(rows.get(key), group) for key in expected}
    states = [x["state"] for x in providers.values()]
    raw = [x["ingestion_state"] for x in providers.values()]
    def aggregate(values):
        if all(v == "SUCCESS" for v in values): return "SUCCESS"
        if all(v == "ERROR" for v in values): return "ERROR"
        if all(v == "UNKNOWN" for v in values): return "UNKNOWN"
        return "PARTIAL"
    return {"state": aggregate(states), "ingestion_state": aggregate(raw),
            "providers": providers, "event_freshness_verified": False,
            "kept": None, "new": None}


def build():
    today = reporting_day(NOW).isoformat()
    report_date = dt.date.fromisoformat(today)
    items, snapshot = tender_snapshot(load("feeds/tenders.json"))
    open_ = [x for x in items if is_open(x, NOW)]   # real closing time (deadline_at), not just the date
    new = [x for x in open_ if x.get("added") == today]
    urgent = sorted([x for x in open_ if is_urgent_for_report(x, report_date)], key=lambda x: x.get("deadline_at") or x.get("deadline") or "")
    # one of each source in turn, largest estimate first, so a single big source cannot fill the list
    by = {}
    for x in sorted(new, key=lambda x: -num(x.get("est"))): by.setdefault(x.get("source"), []).append(x)
    pick = []
    while len(pick) < 6 and any(by.values()):
        for k in list(by):
            if by[k] and len(pick) < 6: pick.append(by[k].pop(0))
    off = load("hz/official.json")
    alerts, excluded_alerts = recent_hazard_alerts(off)
    src = []
    for k, v in (load("feeds/sources_status.json") or {}).items():
        if not isinstance(v, dict) or v.get("state") == "SKIPPED": continue
        src.append({"name": k, "state": public_source_state(k, v),
                    "ingestion_state": v.get("state", "UNKNOWN"),
                    "coverage": v.get("coverage"),
                    "data_freshness": v.get("data_freshness"),
                    "kept": v.get("kept", 0), "new": v.get("new_today", 0)})
    official = off.get("sources") if isinstance(off, dict) else None
    official = official if isinstance(official, dict) else {}
    expected = PROVIDER_FEEDS["official"][2]
    # Keep known source order for existing consumers; add absent expected sources.
    for k in dict.fromkeys([key for key in official if key in expected] + list(expected)):
        v = official.get(k)
        v = v if isinstance(v, dict) else {}
        health = source_public_health(v, "official")
        if k == "usgs":
            fast = usgs_fast_health(off)
            health["fast_collection"] = fast
            if health["state"] == "SUCCESS" and fast["status"] != "WITHIN_AGE_LIMIT":
                health["state"] = "PARTIAL" if fast["status"] in ("STALE", "ERROR") else "UNKNOWN"
        src.append({"name": k.upper(), **health,
                    "kept": v.get("n"), "new": None, "last_ok": v.get("last_ok"),
                    "last_ok_age_seconds": hazard_source_age(v), "error_type": v.get("err"),
                    "http_status": v.get("http_status") if type(v.get("http_status")) is int else None})
    for f, nm, group in (("feeds/econ.json", "World Bank indicators / FX", "econ"),
                         ("feeds/sanctions.json", "Sanctions lists", "sanctions")):
        src.append({"name": nm, **grouped_public_health(load(f), group)})
    return {"updated": NOW.strftime("%Y-%m-%dT%H:%MZ"), "date": today,
            "tender_snapshot": snapshot,
            "hazard_snapshot": {"excluded_recent_rows": excluded_alerts,
                                "date_precision": "UTC_DAY", "max_source_age_seconds": MAX_COLLECTION_AGE_SECONDS,
                                "usgs_max_source_age_seconds": USGS_FAST_MAX_AGE_SECONDS,
                                "usgs_fast_collection": usgs_fast_health(off)},
            "n": {"open": len(open_), "new": len(new), "urgent": len(urgent), "countries": len({x.get("iso") for x in open_ if x.get("iso")}), "alerts": len(alerts),
                  "stale": sum(1 for x in items if x.get("stale")), "unknown_deadline": sum(1 for x in items if DLs(x, NOW) == "unknown")},
            "new": [slim(x) for x in pick], "urgent": [slim(x) for x in urgent[:6]],
            "alerts": [{"t": (a.get("t") or "")[:120], "date": a.get("date", ""), "src": a.get("src", ""), "url": a.get("url", ""), "k": a.get("k", "")} for a in alerts[:6]],
            "src": src}

def write_today():
    # Build and serialize before replacing the last readable report.
    d = build()
    target = os.path.join(D, "feeds", "today.json")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf8",
                                         dir=os.path.dirname(target), delete=False) as fp:
            tmp = fp.name
            json.dump(d, fp, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, target)
        tmp = None
    finally:
        if tmp is not None:
            os.unlink(tmp)
    return d


if __name__ == "__main__":
    d = write_today()
    print("today:", d["n"], "sources", len(d["src"]))
