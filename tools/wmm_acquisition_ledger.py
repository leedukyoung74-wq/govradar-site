#!/usr/bin/env python3
"""Read-only acquisition gap ledger. Candidate evidence never equals verified facts."""
import argparse
import datetime as dt
import json
from collections import Counter,defaultdict
from pathlib import Path
from wmm_industry_routes import make, classify_tenders, read
ROOT=Path(__file__).resolve().parents[1]

def ledger(catalog, requirements, tenders=None, statistics=None, day=None):
    day=day or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    fields=[x["id"] for x in requirements["dimensions"]]
    if len(fields)!=25 or len(set(fields))!=25: raise ValueError("25 distinct fields required")
    countries=catalog["countries"]
    sectors={s["id"] for s in catalog["sectors"]}
    if len(sectors)!=40: raise ValueError("40 sectors required")
    tender_index=defaultdict(set)
    unmatched=[]; unsupported=[]; invalid=[]
    if tenders is not None:
        items=tenders.get("items")
        if not isinstance(items,list) or tenders.get("count")!=len(items):
            raise ValueError("invalid tender snapshot count")
        known=classify_tenders(tenders,catalog)["items"]
        for row in known:
            if not row.get("sid") or not isinstance(row.get("url"),str) or not row["url"].startswith("https://"):
                invalid.append(str(row.get("sid") or "")); continue
            if not row["industry_candidates"]: unmatched.append(str(row["sid"]))
            for sector in row["industry_candidates"]:
                tender_index[(row["iso"],sector)].add(str(row["sid"]))
        unsupported=[str(x.get("sid") or "") for x in items if x.get("iso") not in countries]
    context=defaultdict(list)
    if statistics is not None:
        for code,indicator in statistics.get("indicators",{}).items():
            if indicator.get("status") not in ("SOURCE_RESPONSE_OK","DELAYED"): continue
            if indicator.get("relationship")!="CONTEXT_INDICATOR_NOT_EXACT_INDUSTRY_SIZE": continue
            for iso,obs in indicator.get("observations",{}).items():
                if iso not in countries or type(obs.get("year")) is not int or obs["year"]>day.year: continue
                for sector in indicator.get("related_industries",[]):
                    if sector in sectors:
                        context[(iso,sector)].append({"indicator":code,"year":obs["year"],
                            "source_status":indicator["status"],"last_success":indicator.get("last_success")})
    routes={}; queue=[]; summary=Counter()
    for iso,country in sorted(countries.items()):
        for route in country["industries"]:
            sector=route["industry"]; key=iso+"/"+sector
            if key in routes: raise ValueError("duplicate route")
            local=route["local_specialist_candidates"]
            candidates=sorted(tender_index.get((iso,sector),set()))
            ctx=context.get((iso,sector),[])
            states={"public_tender":"CANDIDATE_UNVERIFIED"} if candidates else {}
            missing=len(fields)-len(states)
            # Source links, search results and broad statistics don't fill any other field.
            routes[key]={"country":iso,"industry":sector,"local_specialist_candidate_count":len(local),
                         "international_reference_ids":route["international_references"],
                         "field_overrides":states,"missing_evidence_fields":missing,
                         "tender_candidate_ids":candidates,"context_observations":ctx}
            summary["routes"]+=1
            summary["fields"]+=len(fields)
            summary["missing_fields"]+=missing
            summary["candidate_fields"]+=len(states)
            summary["verified_fields"]+=0
            summary["routes_with_local_specialist_candidates"]+=bool(local)
            summary["routes_with_tender_candidates"]+=bool(candidates)
            summary["routes_with_context_statistics"]+=bool(ctx)
            queue.append({"route":key,"priority":0 if not local else 1,"reason":"DISCOVER_LOCAL_SPECIALIST" if not local else "ACQUIRE_FIELD_EVIDENCE",
                          "missing_fields":[f for f in fields if f not in states],"candidate_review_fields":list(states)})
    if len(routes)!=len(countries)*40: raise ValueError("incomplete route ledger")
    # Deterministic rotation by day within priority tier to avoid always selecting the first country.
    ordered=[]
    for priority in (0,1):
        part=sorted((r for r in queue if r["priority"]==priority),key=lambda r:r["route"])
        if part:
            shift=(day.toordinal()*40)%len(part)
            ordered.extend(part[shift:]+part[:shift])
    target=len(countries)*len(sectors)*len(fields)
    return {"schema":1,"status":"ACQUISITION_GAP_LEDGER_NOT_VERIFIED_COVERAGE","audit_day_kst":day.isoformat(),
            "dimensions":requirements["dimensions"],"default_field_status":"MISSING_EVIDENCE",
            "coverage":{**dict(summary),"target_fields":target,"unregistered_region_fields":target-summary["fields"],
                        "target_routes":len(countries)*len(sectors),"pending_region_routes":0},
            "snapshot":{"tender_updated":(tenders or {}).get("updated"),"statistics_checked_at":(statistics or {}).get("checked_at"),
                        "tender_total":len((tenders or {}).get("items",[])),"unclassified_tender_ids":unmatched,
                        "unsupported_geography_tender_ids":unsupported,"invalid_tender_ids":invalid},
            "routes":routes,"discovery_queue":ordered}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--tenders",type=Path)
    p.add_argument("--statistics",type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    def load(path): return json.loads(path.read_text(encoding="utf-8")) if path else None
    result=ledger(make(ROOT),read(ROOT,"src/wmm_acquisition_dimensions.json"),load(a.tenders),load(a.statistics))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print(json.dumps(result["coverage"],ensure_ascii=False,sort_keys=True))
    print("Tender source:",result["snapshot"]["tender_updated"],"total:",result["snapshot"]["tender_total"],
          "unclassified:",len(result["snapshot"]["unclassified_tender_ids"]),"unsupported:",len(result["snapshot"]["unsupported_geography_tender_ids"]))
if __name__=="__main__": main()
