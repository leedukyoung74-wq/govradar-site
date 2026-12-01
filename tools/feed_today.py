#!/usr/bin/env python3
"""Home "today's changes" — no AI. Reads the feeds this run just wrote and writes one small file,
data_branch/feeds/today.json, so the home page needs a single request:
new tenders first seen today, tenders closing within 2 days, newest official hazard alerts (48 h),
and the state of every data source. Nothing here is estimated: every number is a count of items in the feeds."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadline import is_listed_open as is_open, state as DLs
from reporting_clock import reporting_day

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data_branch")
NOW = dt.datetime.now(dt.timezone.utc)

# P0: do not publish a fresh-looking empty homepage when required upstream
# snapshots are missing, damaged or older than the public 30-hour limit.
KST = dt.timezone(dt.timedelta(hours=9))
MAX_AGE = dt.timedelta(hours=30)
MAX_FUTURE = dt.timedelta(minutes=5)

def _read_required(root, relative):
    path = os.path.join(root, relative)
    with open(path, encoding="utf8") as source:
        return json.load(source)

def _stamp(value, *, naive_zone=None):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing_timestamp")
    try:
        result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid_timestamp") from exc
    if result.tzinfo is None:
        if naive_zone is None:
            raise ValueError("timezone_missing")
        result = result.replace(tzinfo=naive_zone)
    return result.astimezone(dt.timezone.utc)

def _is_recent(value, now, *, naive_zone=None):
    try:
        age = now - _stamp(value, naive_zone=naive_zone)
    except ValueError:
        return False
    return -MAX_FUTURE <= age <= MAX_AGE

def validate_required_snapshots(root, now=None):
    """Stop publishing, preserve last known good today.json, and report the defect.

    The separate scheduled source writers may fail independently. Never equate
    a new home summary timestamp with successfully fetched tender/alert feeds.
    This is a CLI publication gate; build() stays a pure summarizer for tests.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now_timezone_missing")
    now = now.astimezone(dt.timezone.utc)
    tenders = _read_required(root, "feeds/tenders.json")
    if not isinstance(tenders, dict):
        raise ValueError("tenders_not_object")
    rows = tenders.get("items")
    if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
        raise ValueError("tenders_items_invalid")
    if type(tenders.get("count")) is not int or tenders["count"] != len(rows):
        raise ValueError("tenders_count_mismatch")
    if not _is_recent(tenders.get("updated"), now):
        raise ValueError("tenders_missing_or_stale")

    statuses = _read_required(root, "feeds/sources_status.json")
    if not isinstance(statuses, dict) or not statuses:
        raise ValueError("source_status_missing")
    accepted = {"SUCCESS", "PARTIAL", "EMPTY_SUCCESS"}
    if not any(
        isinstance(v, dict)
        and v.get("state") in accepted
        and k != "DAPA (Korea)"  # archival-only samples do not prove current bids
        and _is_recent(v.get("last_success"), now)
        for k, v in statuses.items()
    ):
        raise ValueError("no_recent_successful_live_tender_source")

    official = _read_required(root, "hz/official.json")
    if not isinstance(official, dict) or not isinstance(official.get("items"), dict):
        raise ValueError("official_items_missing_or_invalid")
    if not isinstance(official.get("sources"), dict) or not official["sources"]:
        raise ValueError("official_source_status_missing")
    if any(not isinstance(items, list) for items in official["items"].values()):
        raise ValueError("official_alert_items_invalid")
    if not _is_recent(official.get("checked"), now, naive_zone=KST):
        raise ValueError("official_snapshot_missing_or_stale")
    if not any(
        isinstance(v, dict) and v.get("ok") is True
        and _is_recent(v.get("last_ok"), now, naive_zone=KST)
        for v in official["sources"].values()
    ):
        raise ValueError("no_recent_successful_official_source")
    return {"status": "REQUIRED_INPUTS_OK",
            "tender_rows": len(rows),
            "live_tender_sources": sum(1 for k,v in statuses.items()
                if k != "DAPA (Korea)" and isinstance(v,dict)
                and v.get("state") in accepted and _is_recent(v.get("last_success"),now))}

def load(p):
    try:
        with open(os.path.join(D, p), encoding="utf8") as source:
            return json.load(source)
    except (OSError, UnicodeError, ValueError, TypeError):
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

def public_source_state(name, record, now=None):
    """Separate provider success, archival provenance and independent freshness."""
    now = now or NOW
    if not isinstance(record, dict):
        return "ERROR"
    raw = str(record.get("state") or "UNKNOWN")
    if raw in ("SUCCESS", "EMPTY_SUCCESS", "PARTIAL"):
        if (name == "DAPA (Korea)" and
                record.get("data_freshness") == "HISTORICAL_SAMPLE" and
                record.get("date_filter_verified") is False and
                record.get("kept", 0) in (0, "0")):
            return "HISTORICAL_ONLY"
        # A success from 31 hours ago cannot be displayed as CURRENT merely
        # because another source refreshed the homepage five minutes ago.
        if not _is_recent(record.get("last_success"), now):
            return "STALE"
        if (name == "SAM.gov (US)" and
                (record.get("coverage_partial") is True or
                 record.get("coverage") == "BOUNDED_PAGES_NOT_ALL_US_NOTICES")):
            return "PARTIAL"
    return raw


def official_source_state(record, now=None):
    """Per-agency last_ok, not shared hz/official.json 'checked' timestamp."""
    now = now or NOW
    if not isinstance(record, dict) or record.get("ok") is not True:
        return "ERROR"
    if not _is_recent(record.get("last_ok"), now, naive_zone=KST):
        return "STALE"
    return "SUCCESS"


def build():
    today = reporting_day(NOW).isoformat()
    items = (load("feeds/tenders.json").get("items") or [])
    open_ = [x for x in items if is_open(x, NOW)]   # real closing time (deadline_at), not just the date
    new = [x for x in open_ if x.get("added") == today]
    urgent = sorted([x for x in open_ if x.get("urgent")], key=lambda x: x.get("deadline_at") or x.get("deadline") or "")
    # one of each source in turn, largest estimate first, so a single big source cannot fill the list
    by = {}
    for x in sorted(new, key=lambda x: -num(x.get("est"))): by.setdefault(x.get("source"), []).append(x)
    pick = []
    while len(pick) < 6 and any(by.values()):
        for k in list(by):
            if by[k] and len(pick) < 6: pick.append(by[k].pop(0))
    off = load("hz/official.json")
    cut = (NOW - dt.timedelta(hours=48)).date().isoformat()
    # Alert event timestamps remain UTC; never promote tomorrow UTC as an observed past alert.
    alert_utc_today = NOW.date().isoformat()
    # alerts dated in the last 48 h (future dates, e.g. an asteroid's approach day, are not "new")
    # A cached alert from an agency whose last successful fetch is older than
    # the freshness limit must not be presented as a newly verified official
    # alert simply because a different agency refreshed the shared snapshot.
    # Preserve the stale agency health below; do not invent an "all clear".
    agency_status = off.get("sources") or {}
    alerts = sorted([
        dict(a, date=iso_date(a.get("date")))
        for agency, rows in (off.get("items") or {}).items()
        if official_source_state(agency_status.get(agency), NOW) == "SUCCESS"
        for a in rows if isinstance(a, dict)
        if cut <= iso_date(a.get("date")) <= alert_utc_today
    ], key=lambda a: a["date"], reverse=True)
    src = []
    for k, v in (load("feeds/sources_status.json") or {}).items():
        if not isinstance(v, dict) or v.get("state") == "SKIPPED": continue
        src.append({"name": k, "state": public_source_state(k, v, NOW),
                    "ingestion_state": v.get("state", "UNKNOWN"),
                    "coverage": v.get("coverage"),
                    "data_freshness": v.get("data_freshness"),
                    "kept": v.get("kept", 0), "new": v.get("new_today", 0)})
    for k, v in (off.get("sources") or {}).items():
        src.append({"name": k.upper(), "state": official_source_state(v, NOW), "kept": v.get("n", 0), "new": None})
    for f, nm in (("feeds/econ.json", "World Bank indicators / FX"), ("feeds/sanctions.json", "Sanctions lists")):
        s = load(f).get("src") or {}
        if s: src.append({"name": nm, "state": "SUCCESS" if all(x.get("ok") for x in s.values()) else ("PARTIAL" if any(x.get("ok") for x in s.values()) else "ERROR"), "kept": None, "new": None})
    return {"updated": NOW.strftime("%Y-%m-%dT%H:%MZ"), "date": today,
            "n": {"open": len(open_), "new": len(new), "urgent": len(urgent), "countries": len({x.get("iso") for x in open_ if x.get("iso")}), "alerts": len(alerts),
                  "stale": sum(1 for x in items if x.get("stale")), "unknown_deadline": sum(1 for x in items if DLs(x, NOW) == "unknown")},
            "new": [slim(x) for x in pick], "urgent": [slim(x) for x in urgent[:6]],
            "alerts": [{"t": (a.get("t") or "")[:120], "date": a.get("date", ""), "src": a.get("src", ""), "url": a.get("url", ""), "k": a.get("k", "")} for a in alerts[:6]],
            "src": src}

if __name__ == "__main__":
    try:
        proof = validate_required_snapshots(D)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print("HOME_PUBLISH_BLOCKED", type(error).__name__, str(error), file=sys.stderr)
        raise SystemExit(2)
    print("HOME_PREFLIGHT", json.dumps(proof, ensure_ascii=False))
    d = build()
    with open(os.path.join(D, "feeds", "today.json"), "w", encoding="utf8") as output:
        json.dump(d, output, ensure_ascii=False, separators=(",", ":"))
    print("today:", d["n"], "sources", len(d["src"]))
