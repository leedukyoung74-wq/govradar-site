#!/usr/bin/env python3
"""QA58 one-shot exact notice reconciliation. No feed writes or substitution.

qterm is a search hint, NOT an exact-ID contract. Returned ID must match.
Tail ordering is not assumed. At most five requests, stop on any HTTP error.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.error
import wb_alternate_review as wb
import source_health as sh
import source_health_state as st

MAX_TARGETS = 3

def field_diagnostics(primary, alternate):
    a,b=wb.normalized(primary),wb.normalized(alternate,True)
    result={}
    for key in ("project_id","notice_type","published","deadline"):
        x,y=a[key],b[key]
        status=("MISSING_BOTH" if x is None and y is None else
                "MISSING_PRIMARY" if x is None else "MISSING_ALTERNATE" if y is None else
                "MATCH" if x==y else "CONFLICT")
        result[key]=status
    return result

def reconcile(health, registry, now, transport=wb.get):
    generated=st.validate_report(health)
    out={"schema":"wmm.wb_identity_review.v1","checked_at":sh.stamp(now),
         "requests":0,"steps":[],"targets":[],"publication_approved":False,
         "automatic_substitution_allowed":False}
    if now<generated:
        raise ValueError("future state")
    if sh.host_defer_until(health["sources"],wb.PRIMARY,now):
        return {**out,"verdict":"HOLD_PRIMARY_COOLDOWN"}
    if "INT-WB-NOTICES" not in {x[0] for x in sh.approved_pilot(registry)}:
        return {**out,"verdict":"HOLD_PRIMARY_POLICY"}
    def query(endpoint,params,route):
        out["requests"]+=1
        result,meta=transport(endpoint,params)
        out["steps"].append({"route":route,**meta})
        return result
    try:
        params={"datasetId":"DS00979","resourceId":"RS00909","type":"json"}
        first=query(wb.ALTERNATE,{**params,"top":1,"skip":0},"count")
        count=first.get("count")
        if type(count) is not int or not 1<=count<=1000000 or not isinstance(first.get("data"),list) or len(first["data"])!=1:
            raise ValueError("invalid count")
        out["reported_count"]=count
        tail=query(wb.ALTERNATE,{**params,"top":wb.MAX_ROWS,"skip":max(0,count-wb.MAX_ROWS)},"tail")
        data=tail.get("data")
        if not isinstance(data,list) or not data or len(data)>wb.MAX_ROWS:
            raise ValueError("invalid tail")
        records=wb.unique(data,True)
        eligible=[x for x in records.values() if x["project_id"] and x["published"] and dt.timedelta(0)<=now.date()-x["published"]<=dt.timedelta(days=7)]
        eligible.sort(key=lambda x:(x["published"],x["id"]),reverse=True)
        out["recent_identifiable_candidates"]=len(eligible)
        for target in eligible[:MAX_TARGETS]:
            ident=target["id"]
            row={"notice_id":ident,"project_id":target["project_id"],"published":target["published"].isoformat()}
            out["targets"].append(row)
            response=query(wb.PRIMARY,{"format":"json","rows":20,"os":0,"qterm":ident},"search_by_notice")
            raw=response.get("procnotices")
            if not isinstance(raw,list) or len(raw)>20:
                raise ValueError("invalid search results")
            normalized=wb.unique(raw)
            row["returned_rows"]=len(raw)
            row["exact_identity_found"]=ident in normalized
            row["other_identity_rows"]=sum(i!=ident for i in normalized)
            if ident not in normalized:
                row["verdict"]="HOLD_ID_NOT_FOUND"
                continue
            original=next(x for x in raw if wb.notice_id(x)==ident)
            alternate=next(x for x in data if wb.notice_id(x,True)==ident)
            row["comparison"]=wb.compare([original],[alternate],now.date())
            row["field_diagnostics"]=field_diagnostics(original,alternate)
            row["has_field_conflict"]=any(v=="CONFLICT" for v in row["field_diagnostics"].values())
            # Do not conflate type and date agreement with present open status.
            row["verdict"]=row["comparison"]["verdict"]
            row["current_open_status"]="UNKNOWN"
        out["exact_identity_count"]=sum(x.get("exact_identity_found") is True for x in out["targets"])
        out["exact_field_count"]=sum(x.get("comparison",{}).get("exact_field_matches",0) for x in out["targets"])
        out["verdict"]="HOLD_FULL_EQUIVALENCE_UNVERIFIED"
    except urllib.error.HTTPError as e:
        out.update(verdict="HOLD_HTTP_ERROR",http=e.code,rate_limited=e.code==429 or (e.code==503 and bool(e.headers and e.headers.get("Retry-After"))))
    except (ValueError,TypeError,OSError,TimeoutError) as e:
        out.update(verdict="HOLD_READBACK_FAILURE",error_type=type(e).__name__)
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument("state_repo",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    previous=st.read_committed(a.state_repo)
    registry=json.loads((sh.ROOT/"tools/sources/registry.json").read_text())
    r=reconcile(previous["report"],registry,dt.datetime.now(sh.UTC))
    sh.atomic_write(a.output,r)
    print("QA58_IDENTITY "+json.dumps(r,ensure_ascii=False))

if __name__=="__main__":
    main()
