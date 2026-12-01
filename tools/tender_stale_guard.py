"""Pure, offline guards for tender carry-forward and urgent labels."""
from datetime import datetime, timezone, timedelta


def carry_since(notice, now, stamp, max_hours=48):
    """Return a valid UTC stale origin, or None when carry must stop.

    A previously stale record cannot acquire a fresh grace period merely
    because its original timestamp was lost. Invalid/future origins fail closed.
    """
    origin = notice.get("stale_since")
    if not origin:
        if notice.get("stale") is True or notice.get("verify") == "partial":
            return None
        origin = stamp
    if not isinstance(origin, str) or now.tzinfo is None:
        return None
    try:
        since = datetime.strptime(origin, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
        age = now - since
    except (ValueError, TypeError, OverflowError):
        return None
    return origin if timedelta(0) <= age < timedelta(hours=max_hours) else None


def allow_urgent(notice, date_flag):
    """A stale/partial record is never an urgent verified opportunity."""
    return bool(date_flag and notice.get("stale") is not True
                and notice.get("verify") != "partial")
