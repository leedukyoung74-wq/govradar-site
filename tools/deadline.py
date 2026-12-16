"""One deadline rule for the feeds (Python side of web/dl.js).
A deadline_at with a time and offset closes at that instant. A date with no time stays open until that date has
ended everywhere (23:59:59 at UTC-12). Used by feed_cty.py and feed_today.py so server counts match the pages."""
import datetime as dt, re

RX = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?))?(Z|[+-]\d{2}:?\d{2})?$")

def closes_at(deadline_at="", deadline=""):
    a = str(deadline_at or deadline or "").strip()
    m = RX.fullmatch(a)
    if not m:
        return None, False
    try:
        d = dt.date.fromisoformat(m.group(1))
        t = dt.time.fromisoformat(m.group(2)) if m.group(2) else None
        zone = m.group(3)
        tz = None
        if zone == "Z":
            tz = dt.timezone.utc
        elif zone:
            h, minute = int(zone[1:3]), int(zone[-2:])
            if h > 23 or minute > 59:
                return None, False
            tz = dt.timezone((1 if zone[0] == "+" else -1) * dt.timedelta(hours=h, minutes=minute))
        if t is not None and tz is not None:
            return dt.datetime.combine(d, t, tz), True
        # Date or valid local clock without offset: no inferred timezone.
        # Date with an explicit offset: close at the end of that local day.
        return dt.datetime.combine(d, dt.time(23, 59, 59), tz or dt.timezone(dt.timedelta(hours=-12))), False
    except (ValueError, OverflowError):
        return None, False

def state(x, now=None):
    """"open" (exact time ahead) | "date_only" (date without time, kept until the day ends at UTC-12) | "closed" | "unknown"."""
    now = now or dt.datetime.now(dt.timezone.utc)
    c, timed = closes_at(x.get("deadline_at"), x.get("deadline"))
    if c is None: return "unknown"
    if now >= c: return "closed"
    return "open" if timed else "date_only"

def is_open(x, now=None):
    """Counts as an open tender: a readable deadline still ahead. Unknown or impossible deadlines are NOT open."""
    return state(x, now) in ("open", "date_only")

def is_listed_open(x, now=None):
    """Open AND verified: items whose re-verification is delayed (stale) are shown with a label but kept out of
    open counts, new/urgent lists and alerts."""
    return is_open(x, now) and not x.get("stale") and x.get("verify") != "partial"


def deadline_breakdown(items, now=None):
    """Split the existing listed count without asserting live publisher status.

    'exact' means an explicit time and UTC offset, not a fresh by-ID check.
    'uncertain' remains a review candidate, never a precise countdown.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    counts = {"exact": 0, "uncertain": 0}
    for x in items:
        if not is_listed_open(x, now):
            continue
        counts["exact" if state(x, now) == "open" else "uncertain"] += 1
    return counts
