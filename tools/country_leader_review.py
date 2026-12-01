#!/usr/bin/env python3
"""Offline decision support. The caller supplies reviewed, role-specific official evidence.
No network, automatic replacement, or political prediction. Names are compared only
in the same canonical spelling; unresolved aliases remain SUSPECT.
"""
import datetime as dt
import re
import unicodedata
from urllib.parse import urlsplit

COUNTRY_ROLES = {"head_of_state", "head_of_government"}
REGION_ROLES = {"regional_head", "regional_head_of_government"}
STATES = {"CONFIRMED_CHANGE", "SUSPECT", "NO_CHANGE", "UNKNOWN"}


def name_key(value):
    if not isinstance(value, str):
        return ""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def check_date(value, today):
    try:
        day = dt.date.fromisoformat(value)
        return day.isoformat() == value and 0 <= (today-day).days <= 14
    except (ValueError, TypeError):
        return False


def verified_evidence(row, iso, role, today, authority_registry):
    if not isinstance(row, dict) or row.get("iso") != iso or row.get("role") != role:
        return False
    if row.get("review_status") != "SOURCE_CONTENT_VERIFIED" or not check_date(row.get("checked"), today):
        return False
    if not name_key(row.get("name")) or row.get("current_holder") is not True:
        return False
    try:
        parsed = urlsplit(row.get("url", ""))
        host = parsed.hostname
        if parsed.scheme != "https" or not host or parsed.username or parsed.password or parsed.port not in (None, 443):
            return False
    except (TypeError, ValueError):
        return False
    # An authority registry must be separately approved, not derived from the
    # evidence document itself. Count distinct institutions, not repeated URLs.
    allowed = authority_registry.get(iso, {})
    return bool(row.get("institution") and allowed.get(host) == row.get("institution"))


def classify(iso, role, previous, evidence, authority_registry, today, auto_candidates=()):
    result = {"iso": iso, "role": role, "status": "UNKNOWN", "reason": "INSUFFICIENT_EVIDENCE",
              "official_institutions": 0, "automatic_write": False, "proposed_name": None}
    region = bool(re.fullmatch(r"[A-Z]{2}-[A-Z0-9]{2,6}", iso))
    country = bool(re.fullmatch(r"[A-Z]{2}", iso))
    if not (region or country) or role not in (REGION_ROLES if region else COUNTRY_ROLES):
        result["reason"] = "INVALID_JURISDICTION_OR_ROLE"
        return result
    if not name_key(previous):
        result["reason"] = "BASELINE_UNKNOWN"
        return result
    # Do not treat a sovereign's auto-facts as regional leadership.
    auto = set() if region else {name_key(x) for x in auto_candidates if name_key(x)}
    valid = [r for r in evidence if verified_evidence(r, iso, role, today, authority_registry)]
    institutions = {r["institution"] for r in valid}
    names = {name_key(r["name"]) for r in valid}
    result["official_institutions"] = len(institutions)
    old = name_key(previous)
    if len(names) > 1:
        result.update(status="SUSPECT", reason="OFFICIAL_EVIDENCE_CONFLICT")
    elif len(institutions) >= 2 and len(names) == 1:
        candidate = next(iter(names))
        if candidate == old:
            result.update(status="NO_CHANGE", reason="TWO_OFFICIAL_INSTITUTIONS_AGREE")
        else:
            result.update(status="CONFIRMED_CHANGE", reason="TWO_OFFICIAL_INSTITUTIONS_AGREE",
                          proposed_name=valid[0]["name"])
    elif any(n != old for n in names | auto):
        result.update(status="SUSPECT", reason="UNCONFIRMED_DIFFERENCE")
    else:
        result["reason"] = "NO_INDEPENDENT_CORROBORATION"
    return result
