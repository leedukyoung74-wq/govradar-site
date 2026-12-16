#!/usr/bin/env python3
"""Bounded World Bank shadow intake. No feed writes or publication permission.

All alternate records are review candidates only. Compare exact identities,
classify terminal records separately, retain field-level provenance and hashes.
No automatic enrichment of a missing authoritative deadline or status.
"""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.error
import wb_alternate_review as wb
import wb_notice_policy as policy
import source_health as sh
import source_health_state as st

LIMIT=5
FIELDS=("project_id","notice_type","published","deadline")

def classify(primary, alternate, today, primary_hash, alternate_hash):
    a=wb.normalized(primary)
    b=wb.normalized(alternate,True)
    if not a["id"] or a["id"]!=b["id"]:
        raise ValueError("identity mismatch")
    p=policy.check(primary)
    fields={}
    for key in FIELDS:
        x,y=a[key],b[key]
        if key=="deadline":
            # Strict authoritative date parsing rather than accepting a prefix.
            x=p["deadline"]
        if isinstance(x,dt.date): x=x.isoformat()
        if isinstance(y,dt.date): y=y.isoformat()
        state=("MISSING_BOTH" if x is None and y is None else
               "MISSING_PRIMARY" if x is None else "MISSING_ALTERNATE" if y is None else
               "MATCH" if x==y else "CONFLICT")
        fields[key]={"primary":x,"alternate":y,"comparison":state}
    states={k:v["comparison"] for k,v in fields.items()}
    core=all(states[k]=="MATCH" for k in FIELDS[:3])
    fresh=bool(a["published"] and dt.timedelta(0)<=today-a["published"]<=dt.timedelta(days=7))
    if not core or not fresh:
        verdict="HOLD_CORE_FIELDS_OR_FRESHNESS"
    elif p["kind"]=="AWARD" and p["reason"]=="award-notice" and policy.text(primary.get("notice_status"))=="published":
        # A deadline is not required for historical award classification;
        # do not claim the award amount, winner, or actual contract status.
        verdict="HISTORY_REVIEW_ONLY"
    elif p["reason"]:
        verdict="HOLD_PRIMARY_POLICY"
    elif states["deadline"]!="MATCH":
        verdict="HOLD_DEADLINE"
    elif dt.date.fromisoformat(p["deadline"])<=today:
        verdict="HOLD_EXPIRED_OR_SAME_DAY"
    else:
        verdict="SOLICITATION_REVIEW_CANDIDATE"
    return {"notice_id":a["id"],"kind":p["kind"],"fields":fields,
            "primary_response_sha256":primary_hash,"alternate_response_sha256":alternate_hash,
            "field_source":{"primary":wb.PRIMARY,"alternate":wb.ALTERNATE,"dataset":"DS00979","resource":"RS00909"},
            "primary_policy_reason":p["reason"],"primary_status":policy.text(primary.get("notice_status")),
            "deadline_required":p["deadline_required"],
            "current_open_status":"UNVERIFIED","verdict":verdict,
            "publication_approved":False,"automatic_substitution_allowed":False}

def run(health, registry, now, transport=wb.get):
    generated=st.validate_report(health)
    if now<generated: raise ValueError("future state")
    out={"schema":"wmm.wb_shadow_intake.v1","checked_at":sh.stamp(now),"requests":0,
         "steps":[],"records":[],"sample_scope":"LAST_PAGE_NOT_COMPLETE_OR_DATE_SORTED",
         "publication_approved":False,"automatic_substitution_allowed":False,
         "verdict":"HOLD_NO_PUBLICATION"}
    if sh.host_defer_until(health["sources"],wb.PRIMARY,now):
        return {**out,"verdict":"HOLD_PRIMARY_COOLDOWN"}
    if "INT-WB-NOTICES" not in {x[0] for x in sh.approved_pilot(registry)}:
        return {**out,"verdict":"HOLD_PRIMARY_POLICY"}
    def get(url,params,route):
        out["requests"]+=1
        obj,meta=transport(url,params)
        out["steps"].append({"route":route,**meta})
        return obj,meta
    try:
        params={"datasetId":"DS00979","resourceId":"RS00909","type":"json"}
        first,_=get(wb.ALTERNATE,{**params,"top":1,"skip":0},"count")
        count=first.get("count")
        if type(count) is not int or not 1<=count<=1000000 or not isinstance(first.get("data"),list) or len(first["data"])!=1:
            raise ValueError("invalid count")
        out["reported_count"]=count
        tail,meta=get(wb.ALTERNATE,{**params,"top":wb.MAX_ROWS,"skip":max(0,count-wb.MAX_ROWS)},"tail")
        raw=tail.get("data")
        if not isinstance(raw,list) or not raw or len(raw)>wb.MAX_ROWS:
            raise ValueError("invalid sample")
        alt_hash=meta["sha256"]
        records=wb.unique(raw,True)
        out["sample_rows"]=len(raw)
        out["identifiable_rows"]=len(records)
        eligible=[r for r in records.values() if r["published"] and dt.timedelta(0)<=now.date()-r["published"]<=dt.timedelta(days=7)]
        # Deliberately include different kinds instead of taking all top IDs.
        eligible.sort(key=lambda r:(r["published"],r["id"]),reverse=True)
        groups={}
        for r in eligible:
            groups.setdefault(policy.kind(r["notice_type"]),[]).append(r)
        selected=[]
        for k in ("SOLICITATION","AWARD","CANCELLED","PLAN","UNKNOWN"):
            if groups.get(k): selected.append(groups[k][0])
        remaining=[r for r in eligible if r not in selected]
        selected=(selected+remaining)[:LIMIT]
        out["eligible_rows"]=len(eligible)
        out["selected_rows"]=len(selected)
        for target in selected:
            sid=target["id"]
            obj,pm=get(wb.PRIMARY,{"format":"json","rows":20,"os":0,"qterm":sid,"fl":"*"},"exact_notice_review")
            rows=obj.get("procnotices")
            if not isinstance(rows,list) or len(rows)>20:
                raise ValueError("invalid primary rows")
            primary=policy.exact_record(obj,sid)
            if primary is None:
                out["records"].append({"notice_id":sid,"verdict":"HOLD_ID_NOT_UNIQUE",
                    "publication_approved":False,"automatic_substitution_allowed":False})
                continue
            alt=next(x for x in raw if wb.notice_id(x,True)==sid)
            out["records"].append(classify(primary,alt,now.date(),pm["sha256"],alt_hash))
        out["verdict"]="SHADOW_SAMPLE_ONLY"
    except urllib.error.HTTPError as e:
        out.update(verdict="HOLD_HTTP_ERROR",http=e.code,rate_limited=e.code==429 or (e.code==503 and bool(e.headers and e.headers.get("Retry-After"))))
    except (ValueError,TypeError,KeyError,OSError,TimeoutError) as e:
        out.update(verdict="HOLD_READBACK_FAILURE",error_type=type(e).__name__)
    out["classification_counts"]=dict(Counter(x["verdict"] for x in out["records"]))
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument("state_repo",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    # Output is always a review artifact outside the production checkout.
    if a.output.resolve().is_relative_to(sh.ROOT.resolve()) or a.output.resolve().is_relative_to(a.state_repo.resolve()):
        raise ValueError("output must be outside repository checkouts")
    previous=st.read_committed(a.state_repo)
    reg=json.loads((sh.ROOT/"tools/sources/registry.json").read_text())
    result=run(previous["report"],reg,dt.datetime.now(sh.UTC))
    sh.atomic_write(a.output,result)
    print("QA60_SHADOW "+json.dumps(result,ensure_ascii=False))

if __name__=="__main__":
    main()
