"""Offline review of manually captured modernized PhilGEPS notice pairs.
No scraping, network, guessed API, commercial reuse approval or live import.
The field names below are WMM review fields, NOT a provider API schema.
Quarterly exports are historical evidence only.
"""
import datetime as dt
import re
from urllib.parse import urlsplit

BULLETIN = "https://philgeps.gov.ph/Indexes/index"
DATASETS = "https://philgeps.gov.ph/CmsHomePages/open-data"
MIGRATION = "https://ps-philgeps.gov.ph/home/index.php/about-ps/news/8914-final-batch-of-philgeps-1-5-decommissioning-and-full-implementation-of-the-mphilgeps-ebidding-facility-for-all-procuring-entities"
ID = re.compile(r"[0-9]{1,12}")
FIELDS = ("notice_id", "title", "buyer", "closing_label")

def canonical_url(value, notice_id):
    if not isinstance(value,str) or not isinstance(notice_id,str) or not ID.fullmatch(notice_id):
        return False
    # Exact known public route, no alternate host, query, fragment or credentials.
    return value == "https://philgeps.gov.ph/Indexes/viewLiveTenderDetails/" + notice_id

def route_plan():
    return {"country":"PH", "migration_reference":MIGRATION,
            "legacy_new_posting_ended":"2026-10-31",
            "current_bulletin":BULLETIN,
            "historical_datasets":DATASETS,
            "historical_not_live":True,
            "commercial_reuse_verified":False,
            "automated_access_verified":False,
            "official_live_api_verified":False,
            "production_import":False}

def review_pair(listing, detail, now):
    if not isinstance(now,dt.datetime) or now.utcoffset() is None:
        raise ValueError("aware review clock required")
    out={"iso":"PH", "source":"mPhilGEPS", "result":"HOLD",
         "open_verified":False,"production_import":False}
    if not isinstance(listing,dict) or not isinstance(detail,dict):
        return {**out,"reason":"INVALID_PAIR"}
    if any(not isinstance(x.get(k),str) or not x[k].strip() for x in (listing,detail) for k in FIELDS):
        return {**out,"reason":"MISSING_REVIEW_FIELD"}
    if any(listing[k]!=detail[k] for k in FIELDS):
        return {**out,"reason":"LIST_DETAIL_MISMATCH"}
    sid=detail["notice_id"]
    if not canonical_url(listing.get("url"),sid) or not canonical_url(detail.get("url"),sid):
        return {**out,"reason":"INVALID_CANONICAL_NOTICE"}
    if detail.get("status")!="Published":
        return {**out,"reason":"NOTICE_STATUS_NOT_PUBLISHED"}
    # The observed human-readable closing label has no explicit offset.
    # Parse only the fixed English-month shape; do not infer a timezone.
    raw=detail["closing_label"]
    try:
        day=dt.datetime.strptime(raw,"%d-%b-%Y %I:%M %p")
    except ValueError:
        return {**out,"reason":"INVALID_CLOSING_LABEL"}
    if day.date() < now.astimezone(dt.timezone(dt.timedelta(hours=8))).date():
        return {**out,"reason":"PAST_LOCAL_CALENDAR_DATE"}
    return {**out,"notice_id":sid,"url":detail["url"],
            "closing_label":raw,"reason":"CLOCK_LOT_STATUS_AND_REUSE_UNVERIFIED"}
