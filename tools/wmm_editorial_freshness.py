"""Read-only country editorial freshness audit, not a work queue or live evidence.

Requires existing export/countries and export/regions. Absent files are unknown,
never counted as a successful update. Only proposes a bounded review batch.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import re

KST=dt.timezone(dt.timedelta(hours=9))
DATE=re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
MAX_BYTES=2_000_000

def read_json(path):
    with path.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError("record too large")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("duplicate key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique)

def day(value, today):
    if not isinstance(value,str) or not DATE.fullmatch(value):
        raise ValueError("invalid date")
    d=dt.date.fromisoformat(value)
    if d>today: raise ValueError("future date")
    return d

def inspect(path,today,threshold):
    try:
        row=read_json(path)
    except FileNotFoundError:
        return {"status":"RECORD_UNAVAILABLE","updated":None,"asof":None,"age_days":None}
    except (OSError,ValueError,TypeError):
        return {"status":"RECORD_INVALID","updated":None,"asof":None,"age_days":None}
    if not isinstance(row,dict):
        return {"status":"RECORD_INVALID","updated":None,"asof":None,"age_days":None}
    try:
        edited=day(row.get("updated"),today)
        researched=day(row.get("asof"),today)
        # A later editorial timestamp never refreshes the research date.
        if researched>edited: raise ValueError("research after edit")
    except (ValueError,TypeError):
        return {"status":"DATE_UNVERIFIED","updated":None,"asof":None,"age_days":None}
    age=(today-researched).days
    return {"status":"REVIEW_DUE" if age>=threshold else "DATED_RECORD_ONLY",
            "updated":edited.isoformat(),"asof":researched.isoformat(),"age_days":age}

def build(root, now, *, threshold=14, batch_size=8):
    if not isinstance(now,dt.datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("aware clock required")
    if type(threshold) is not int or not 1<=threshold<=365 or type(batch_size) is not int or not 1<=batch_size<=8:
        raise ValueError("invalid review policy")
    root=Path(root)
    today=now.astimezone(KST).date()
    countries=read_json(root/"src/countries_meta.json")
    regions=read_json(root/"src/regions.json")
    c={r["iso"]:r for r in countries}; t={r["iso"]:r for r in regions}
    if len(countries)!=193 or len(c)!=193 or len(regions)!=23 or len(t)!=23 or c.keys()&t.keys():
        raise ValueError("registry scope mismatch")
    if any(not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?",iso) for iso in (*c,*t)):
        raise ValueError("invalid registry code")
    if any(r["parent"] not in c for r in regions):
        raise ValueError("region parent mismatch")
    rows=[]
    for scope,index,folder in (("COUNTRY",c,"countries"),("SPECIAL_REGION",t,"regions")):
        for iso in sorted(index):
            result=inspect(root/"export"/folder/(iso+".json"),today,threshold)
            rows.append({"iso":iso,"scope":scope,**result,"live_verified":False})
    states=("RECORD_UNAVAILABLE","RECORD_INVALID","DATE_UNVERIFIED","REVIEW_DUE","DATED_RECORD_ONLY")
    counts={s:sum(x["status"]==s for x in rows) for s in states}
    due=sorted((x for x in rows if x["status"]=="REVIEW_DUE"),
               key=lambda x:(-x["age_days"],x["iso"]))
    unresolved=[x["iso"] for x in rows if x["status"] in states[:3]]
    return {"schema":"WMM_EDITORIAL_FRESHNESS_AUDIT_V1","report_day_kst":today.isoformat(),
            "scope":{"countries":193,"special_regions":23,"total":216},"threshold_days":threshold,
            "status_counts":counts,"unresolved_record_ids":unresolved,
            "suggested_review_batch":[x["iso"] for x in due[:batch_size]],
            "batch_is_advisory":True,"native_queue_attached":False,
            "new_fact_verified":False,"publication_authorized":False,"records":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default=".")
    a=p.parse_args()
    print(json.dumps(build(a.root,dt.datetime.now(dt.timezone.utc)),ensure_ascii=True))
