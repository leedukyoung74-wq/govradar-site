"""Offline CanadaBuys CSV review; never fetch, publish, or imply live eligibility.

PSPC supporting documentation: tender closing clock is UTC-0500, not a
seasonally changing Ottawa timezone. 'Open' is the tender status. Federal
dataset only. Actual CSV header/schema and access authorization remain
to be verified before enabling a collector.
"""
import csv
import datetime as dt
import io
import re
from urllib.parse import urlsplit, urlunsplit
import deadline as DL

FIELDS = {
    "sid": "referencenumber-numeroreference",
    "title": "title-titre-eng",
    "deadline": "tenderclosingdate-appeloffresdatecloture",
    "url": "noticeurl-urlavis-eng",
}
# Supporting documentation and the current Open Government catalogue
# use different status column names; accept only these documented aliases.
STATUS_FIELDS = ("tenderstatus-appeloffresstatut-eng", "tenderstatus-tenderstatut-eng")
MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 10000
CLOCK = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?$")


def documented_deadline(value):
    raw = value.strip()
    if CLOCK.fullmatch(raw):
        try:
            stamp = dt.datetime.fromisoformat(raw)
            return stamp.replace(tzinfo=dt.timezone(dt.timedelta(hours=-5))).isoformat()
        except ValueError:
            return ""
    instant, exact = DL.closes_at(raw)
    # Explicit offset in supplied data must agree with documented convention.
    if exact and instant.utcoffset() == dt.timedelta(hours=-5):
        return instant.isoformat()
    return ""


def review_csv(text, now):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("aware review time required")
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("review input exceeds limit")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    headers = reader.fieldnames or []
    normalized = [h.strip().casefold() for h in headers]
    status_fields = [name for name in STATUS_FIELDS if name in normalized]
    if (len(set(normalized)) != len(normalized) or not status_fields
            or not set(FIELDS.values()).issubset(normalized)):
        raise ValueError("CanadaBuys review schema mismatch")
    header = dict(zip(normalized, headers))
    seen = {}
    held = set()
    for number, row in enumerate(reader, 1):
        if number > MAX_ROWS:
            raise ValueError("review row limit exceeded")
        if None in row or any(row.get(header[k]) is None for k in (*FIELDS.values(), *status_fields)):
            raise ValueError("malformed CSV row")
        x = {k: row[header[v]].strip() for k,v in FIELDS.items()}
        sid = x["sid"]
        if not sid:
            continue
        # No silent precedence: both fields must affirm Open if both exist.
        if any(row[header[k]].strip().casefold() != "open" for k in status_fields):
            held.add(sid)
            continue
        deadline = documented_deadline(x["deadline"])
        try:
            url = urlsplit(x["url"])
            valid_url = (url.scheme == "https" and url.netloc.lower() == "canadabuys.canada.ca"
                         and url.path.startswith("/en/tender-opportunities/"))
        except ValueError:
            valid_url = False
        if not deadline or not DL.is_open({"deadline_at":deadline},now) or not valid_url or not x["title"]:
            held.add(sid)
            continue
        item = {"sid":sid,"title":x["title"][:220],"deadline_at":deadline,
                "url":urlunsplit(("https","canadabuys.canada.ca",url.path,"",""))}
        if sid in seen and seen[sid] != item:
            held.add(sid)
        seen[sid] = item
    candidates = [seen[k] for k in sorted(seen) if k not in held]
    return {"schema":"canadabuys_offline_review_v1","coverage":"FEDERAL_FILE_SAMPLE_ONLY",
            "checked_at":now.isoformat(),"items":candidates,"held_ids":sorted(held),
            "review_only":True,"production_import":False,"open_verified":False,
            "status_fields_observed":status_fields,"network_requests":0}
