"""Offline procurement gap reconciliation against supplied runtime snapshots.
Historical URL probes do not prove live collection or lawful reuse.
No fetching, publication, source activation, or national-market zero claims.
"""
from collections import Counter
from urllib.parse import urlsplit
import re

def build_tender_gap_review(countries, regions, registry, feed):
    if not isinstance(feed, dict) or not isinstance(feed.get("items"), list):
        raise ValueError("missing tender snapshot")
    items = feed["items"]
    if type(feed.get("count")) is not int or feed["count"] != len(items):
        raise ValueError("snapshot count mismatch")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z", str(feed.get("updated",""))):
        raise ValueError("missing snapshot timestamp")
    country = {x["iso"]:x for x in countries}
    region = {x["iso"]:x for x in regions}
    if len(country)!=193 or len(countries)!=193 or len(region)!=23 or len(regions)!=23 or set(country)&set(region):
        raise ValueError("scope mismatch")
    if not isinstance(registry,list) or len({x["id"] for x in registry})!=len(registry):
        raise ValueError("registry mismatch")
    counts=Counter()
    for x in items:
        if not isinstance(x,dict) or not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]+)?",str(x.get("iso",""))):
            raise ValueError("invalid tender country code")
        counts[x["iso"]]+=1
    rows=[]
    for iso, place in sorted(country.items()):
        portals=[r for r in registry if r.get("kind")=="national-portal" and r.get("iso")==iso]
        if len(portals)>1:
            raise ValueError("ambiguous national portal "+iso)
        p=portals[0] if portals else {}
        status=str(p.get("url_status") or "UNKNOWN") if p else "NO_REGISTRY"
        if counts[iso]:
            action="REVIEW_EXISTING_SAMPLE_COVERAGE"
        elif iso=="KP":
            action="POLICY_REVIEW"
        elif iso=="NZ":
            # GETS Terms 3.2(i)(e), 3.5(iv): robots status cannot grant reuse rights.
            action="REQUIRE_GETS_PERMISSION_OR_LICENSED_ALTERNATIVE"
        elif iso=="CO":
            action="VERIFY_SECOP_OPEN_DATA_SCHEMA_AND_STATUS"
        elif not p or not p.get("url"):
            action="FIND_OFFICIAL_REFERENCE"
        elif p.get("robots")=="disallowed":
            action="AUTHORIZED_ALTERNATIVE_ONLY"
        elif status=="200":
            action="VERIFY_SCHEMA_ACCESS_REUSE"
        elif status=="403":
            action="REVIEW_ACCESS_RESTRICTION"
        elif status in ("301","302","307","308"):
            action="REVIEW_OFFICIAL_REDIRECT"
        else:
            action="VERIFY_OFFICIAL_ROUTE"
        rows.append({"iso":iso,"name":place["en"],"region":place.get("r",""),
          "scope":"sovereign","sample_rows":counts[iso],"historical_url_status":status,
          "historical_probe_date":p.get("checked",""),"robots_recorded":p.get("robots","unknown"),
          "collector_recorded":p.get("collect","UNKNOWN"),"reuse_recorded":p.get("reuse","UNKNOWN"),
          "registry_id":p.get("id"),"reference_url":p.get("url") or None,"next_action":action,
          "policy_reference":("https://www.gets.govt.nz/GetsTermsAndConditions.htm" if iso=="NZ" else
                              "https://www.colombiacompra.gov.co/transparencia/datos-abiertos" if iso=="CO" else None),
          "review_reference":("https://www.datos.gov.co/d/p6dx-8zbt/visualization" if iso=="CO" else None),
          "live_feed_verified":False,"publication_approved":False})
    for iso,place in sorted(region.items()):
        rows.append({"iso":iso,"scope":"special_region","parent_iso":place["parent"],
          "sample_rows":counts[iso],"next_action":"REVIEW_EXACT_REGION_ATTRIBUTION",
          "live_feed_verified":False,"publication_approved":False})
    missing=[r for r in rows if r["scope"]=="sovereign" and r["sample_rows"]==0]
    return {"schema":"wmm.tender_gap_review.v1","snapshot_updated":feed["updated"],
      "snapshot_rows":len(items),"sovereign_with_sample":193-len(missing),
      "sovereign_without_sample":len(missing),
      "special_regions_with_sample":sum(bool(counts[k]) for k in region),
      "outside_scope":sorted(set(counts)-set(country)-set(region)),
      "missing_by_region":dict(sorted(Counter(r["region"] for r in missing).items())),
      "missing_by_historical_status":dict(sorted(Counter(r["historical_url_status"] for r in missing).items())),
      "missing_by_action":dict(sorted(Counter(r["next_action"] for r in missing).items())),
      "records":rows,"network_requests":0,"production_import":False,
      "warning":"Stored sample only; historical HTTP status is not authorization or evidence of live feed completeness."}
