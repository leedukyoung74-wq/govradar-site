#!/usr/bin/env python3
"""Offline evidence gate for WMM data. Trusted adapters must verify source identity,
original publication lineage, timestamp, rights and claim matching. Never fetch,
publish, pay, or accept AI self-attestation as evidence.
"""
import datetime as dt
import re
from urllib.parse import urlsplit

HEX=re.compile(r"[a-f0-9]{64}")
def hash_ok(x):
    return isinstance(x,str) and HEX.fullmatch(x) is not None
def url_ok(x):
    try:
        u=urlsplit(x)
        return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password and u.port in (None,443)
    except (ValueError,TypeError,AttributeError):
        return False
def stamp(x):
    try:
        d=dt.datetime.fromisoformat(x.replace("Z","+00:00"))
        return d if d.tzinfo else None
    except (ValueError,TypeError,AttributeError):
        return None
def gate(claim_hash, evidence, now, max_age_hours, require_independent=True):
    if not hash_ok(claim_hash) or not isinstance(evidence,list) or not isinstance(now,dt.datetime) or now.tzinfo is None or type(max_age_hours) is not int or max_age_hours<1:
        raise ValueError("INVALID_GATE_INPUT")
    primary=False
    origins=set()
    conflicts=0
    valid=0
    for e in evidence:
        if not isinstance(e,dict) or e.get("claim_sha256")!=claim_hash or not hash_ok(e.get("document_sha256")) or not url_ok(e.get("url")):
            continue
        checked=stamp(e.get("checked_at"))
        if checked is None or not dt.timedelta(0)<=now-checked<=dt.timedelta(hours=max_age_hours):
            continue
        if any(e.get(k) is not True for k in ("source_identity_verified","lineage_verified","scope_and_period_match","authorized_reuse","trusted_review")):
            continue
        if not isinstance(e.get("origin_id"),str) or not e["origin_id"].strip():
            continue
        if e.get("verdict")=="CONFLICT":
            conflicts+=1
        elif e.get("verdict")=="MATCH":
            valid+=1
            origins.add(e["origin_id"])
            primary=primary or e.get("authoritative_primary") is True
    state="HOLD_CONFLICT" if conflicts else "HOLD_PRIMARY" if not primary else "HOLD_INDEPENDENT" if require_independent and len(origins)<2 else "EVIDENCE_CANDIDATE_PASS"
    return {"state":state,"valid_matches":valid,"distinct_origins":len(origins),"conflicts":conflicts,"publish_allowed":False,"paid_call_allowed":False}
