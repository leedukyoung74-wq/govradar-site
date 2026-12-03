"""Build the financial research scope from the existing GOV RADAR registries.
No network, risk inference, inherited monetary policy, or publication.
"""
import argparse
import json
from pathlib import Path

DOMAINS=("bank_distress","bank_resolution","corporate_distress","corporate_insolvency",
         "industry_risk","sovereign_financial_risk","retail_cbdc","wholesale_cbdc","monetary_governance")

def build(root):
    root=Path(root)
    def read(path): return json.loads((root/path).read_text(encoding="utf-8"))
    countries=read("src/countries_meta.json")
    regions=read("src/regions.json")
    seed=read("docs/wmm_financial_radar_seed_20261203.json")
    ci={x["iso"]:x for x in countries}
    ri={x["iso"]:x for x in regions}
    if len(countries)!=193 or len(ci)!=193 or len(regions)!=23 or len(ri)!=23 or ci.keys() & ri.keys():
        raise ValueError("scope must be 193 countries and 23 distinct regions")
    if any(x["parent"] not in ci for x in regions):
        raise ValueError("region registry parent mismatch")
    index={**ci,**ri}
    rows={}
    for iso,x in sorted(index.items()):
        rows[iso]={"iso":iso,"name_ko":x["ko"],"name_en":x["en"],
                   "scope":"SPECIAL_REGION" if iso in ri else "COUNTRY",
                   "registry_parent":x.get("parent") if iso in ri else None,
                   "monetary_authority":None,"currency_area":None,
                   "domains":{d:{"status":"RESEARCH_REQUIRED","source_ids":[],
                                  "evidence_count":0,"last_verified_at":None,
                                  "live_verified":False} for d in DOMAINS},
                   "cbdc_milestones":[],"financial_events":[]}
    source_domains={
        "bank_closures":("bank_resolution",),
        "bank_financial_reports_and_resolution":("bank_distress","bank_resolution"),
        "issuer_disclosures_8k_1_03_2_04":("corporate_distress","corporate_insolvency"),
        "issuer_disclosures":("corporate_distress","corporate_insolvency"),
        "supervision_resolution":("bank_distress","bank_resolution"),
        "wholesale_pilot":("wholesale_cbdc",),
        "retail_design":("retail_cbdc",),
        "issued_retail_cbdc":("retail_cbdc",),
        "retail_legal_tender":("retail_cbdc",),
        "retail_rollout":("retail_cbdc",)}
    shared=[]
    seen=set()
    for s in seed["source_registry"]:
        sid=s["id"]
        if sid in seen: raise ValueError("duplicate source id")
        seen.add(sid)
        iso=s["country"]
        if iso is None:
            shared.append(s)
            continue
        if iso not in rows: raise ValueError("unknown source jurisdiction")
        for d in source_domains.get(s["scope"],()):
            slot=rows[iso]["domains"][d]
            slot["source_ids"].append(sid)
            slot["status"]="SOURCE_REGISTERED_NOT_LIVE"
    for e in seed["events"]:
        row=rows[e["country"]]
        row["financial_events"].append(e)
        if e["event_type"]=="REGULATOR_CLOSURE_RECEIVERSHIP":
            slot=row["domains"]["bank_resolution"]
            slot["evidence_count"]+=1
            slot["status"]="DATED_EVIDENCE_NOT_LIVE"
    shared_milestones=[]
    for m in seed["cbdc"]:
        if m["jurisdiction"]=="EURO_AREA":
            shared_milestones.append(m)
            continue
        row=rows[m["jurisdiction"]]
        row["cbdc_milestones"].append(m)
        slot=row["domains"]["retail_cbdc" if m["scope"]=="RETAIL" else "wholesale_cbdc"]
        slot["evidence_count"]+=1
        slot["status"]="DATED_EVIDENCE_NOT_LIVE"
    slots=[s for r in rows.values() for s in r["domains"].values()]
    counts={k:sum(s["status"]==k for s in slots) for k in
            ("RESEARCH_REQUIRED","SOURCE_REGISTERED_NOT_LIVE","DATED_EVIDENCE_NOT_LIVE")}
    return {"schema":"WMM_FINANCIAL_SCOPE_V1","scope":{"countries":193,"special_regions":23,"total":216},
            "domain_count":len(DOMAINS),"research_slots":len(slots),"status_counts":counts,
            "live_verified_jurisdictions":0,"production_deployed":False,
            "shared_sources":shared,"shared_cbdc_milestones":shared_milestones,
            "jurisdictions":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default=".")
    a=p.parse_args()
    print(json.dumps(build(a.root),ensure_ascii=True))
