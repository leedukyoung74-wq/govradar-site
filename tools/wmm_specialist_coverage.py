#!/usr/bin/env python3
"""Read-only quota audit. Counts evidence-record completeness, not truth or model
quality. No network, installation, external calls, customer data or deployment.
Trusted inventory must canonicalize families and verify source contents separately.
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
POLICY=json.loads((ROOT/"docs/wmm_specialist_coverage_policy.json").read_text(encoding="utf-8"))
ID=re.compile(r"[a-z0-9][a-z0-9._/-]{1,119}")

def url_ok(x):
    if not isinstance(x,str):
        return False
    try:
        u=urlsplit(x)
        return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password and u.port in (None,443)
    except ValueError:
        return False

def audit(rows,today):
    if not isinstance(rows,list):
        raise ValueError("inventory must be a list")
    stage_sets={s:set() for s in POLICY["stages"]}
    rejected=0
    duplicates=0
    for r in rows:
        if not isinstance(r,dict):
            rejected+=1;continue
        s=r.get("stage");family=r.get("canonical_family_id")
        try:
            day=dt.date.fromisoformat(r.get("checked_date",""))
        except (ValueError,TypeError):
            rejected+=1;continue
        if (not isinstance(s,str) or s not in stage_sets or not isinstance(family,str)
            or not ID.fullmatch(family) or r.get("kind")!="AI"
            or not url_ok(r.get("official_url")) or not url_ok(r.get("stage_evidence_url"))
            or day>today or any(not isinstance(r.get(k),str) or not r[k].strip()
            for k in ("version","cost_class","license_status"))):
            rejected+=1;continue
        if family in stage_sets[s]:
            duplicates+=1
        stage_sets[s].add(family)
    by={}
    for s,families in stage_sets.items():
        target=POLICY["stages"][s]["minimum"]
        count=len(families)
        by[s]={"target":target,"documented_candidates":count,
               "missing":max(0,target-count),"status":"TARGET_MET_RECORDS_ONLY" if count>=target else "RESEARCH_REQUIRED"}
    return {"scope":"DOCUMENTATION_RECORDS_ONLY_NOT_MODEL_QUALIFICATION",
            "associations":sum(len(x) for x in stage_sets.values()),
            "unique_families":len(set().union(*stage_sets.values())),
            "duplicates":duplicates,"rejected":rejected,"stages":by,
            "paid_call_allowed":False,"install_allowed":False,"publish_allowed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path)
    a=p.parse_args()
    if a.inventory.stat().st_size>8_000_000:
        raise ValueError("inventory size")
    print(json.dumps(audit(json.loads(a.inventory.read_text(encoding="utf-8")),dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()),ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
