"""Country/industry discovery routing: references are not verified feeds.
No outbound requests, credentials, paid calls or published factual claims.
Existing country catalogs remain authoritative; do not manufacture region 24.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from government_business_sites import load_directory, safe_https
from news_reference_directory import make as news_directory
from environment_weather_emergency_sites import load_catalog

def read(root, path):
    return json.loads((Path(root)/path).read_text(encoding="utf-8"))

def match(text, sector):
    return any(re.search(r"(?<!\w)"+re.escape(term)+r"(?!\w)", text, re.I)
               for term in sector["terms"])

def make(root):
    root=Path(root)
    tax=read(root,"src/wmm_industry_taxonomy.json")
    sectors=tax["sectors"]
    refs=tax["international_reference_candidates"]
    if len(sectors)!=40 or {s["id"] for s in sectors}!={f"{i:02d}" for i in range(1,41)}:
        raise ValueError("industry taxonomy mismatch")
    if not all(safe_https(x) for x in refs.values()):
        raise ValueError("unsafe reference")
    meta=read(root,"src/countries_meta.json")
    regions=read(root,"src/regions.json")
    govt,_=load_directory(root)
    news=news_directory(root)["countries"]
    ewe,_=load_catalog(root)
    territory=read(root,"src/territory_official_sources.json")["territories"]
    if len(meta)!=193 or len(regions)!=23 or len({r["iso"] for r in meta+regions})!=216:
        raise ValueError("geography scope changed: review before routing")
    out={}
    for geo in meta+regions:
        iso=geo["iso"]; regional="parent" in geo
        local=[]
        def add(row,kind):
            if row and safe_https(row.get("url","")):
                local.append({"name":row.get("name_en") or row.get("name") or row.get("name_ko") or iso,
                              "url":row["url"],"kind":kind,
                              "status":row.get("verification") or row.get("review") or "reference_only",
                              "scope":row.get("authority_scope") or ("regional" if regional else "national")})
        if regional:
            for category in ("government_business","environment","meteorology","emergency","defence_security","public_health","critical_infrastructure"):
                for row in territory[iso].get(category,[]): add(row,category)
        else:
            for row in govt[iso]: add(row,"government_"+row["category"])
            for category,row in ewe[iso].items(): add(row,category)
        for row in news[iso]["publishers"]: add(row,"publisher")
        for row in news[iso]["supplemental"]: add(row,"supplemental")
        links=[]
        for sector in sectors:
            specific=[i for i,row in enumerate(local) if row["kind"] not in ("publisher","supplemental") and match(row["name"],sector)]
            query='"'+geo["en"]+'" ('+" OR ".join('"'+t+'"' for t in sector["terms"])+")"
            links.append({"industry":sector["id"],"local_specialist_candidates":specific,
                          "international_references":sector["international"],
                          "discovery_url":"https://www.google.com/search?"+urlencode({"q":query}),
                          "status":"DISCOVERY_ROUTE_ONLY","live_verified":False})
        out[iso]={"kind":"region" if regional else "country","ko":geo["ko"],"en":geo["en"],
                  "parent":geo.get("parent"),"local_references":local,"industries":links}
    return {"schema":1,"status":"REFERENCE_ROUTING_NOT_LIVE_COLLECTION","sectors":sectors,
            "international_reference_candidates":refs,"countries":out,
            "coverage":{"countries":193,"regions":23,"region_target":24,"region_pending":1,
                        "industry_count":40,"routes":len(out)*40,"target_routes":217*40,
                        "live_verified_routes":0}}

def classify_tenders(doc, catalog):
    """Read existing public feed only; tags are candidates, not verified sector facts."""
    rows=[]
    for row in doc.get("items",[]):
        iso=row.get("iso")
        if iso not in catalog["countries"]: continue
        text=" ".join(str(row.get(k) or "") for k in ("title","buyer","type","project"))
        tags=[s["id"] for s in catalog["sectors"] if match(text,s)]
        rows.append({"iso":iso,"sid":row.get("sid"),"url":row.get("url"),
                     "industry_candidates":tags,"status":"KEYWORD_CANDIDATE" if tags else "UNCLASSIFIED"})
    return {"status":"NOT_FACT_CHECKED","source_updated":doc.get("updated"),"items":rows}

def render(catalog, iso, lang):
    from html import escape
    if iso not in catalog["countries"]: return ""
    row=catalog["countries"][iso]
    ko=lang=="ko"
    title="산업별 웹 출처 및 검색" if ko else "Industry source discovery"
    note=("40개 산업군의 조사 경로입니다. 자동 수집 및 사실 검증 완료를 의미하지 않습니다." if ko else
          "40 industry discovery routes. Links do not establish automated collection or factual verification.")
    items=[]
    for sector,route in zip(catalog["sectors"],row["industries"]):
        label=sector["ko" if ko else "en"]
        items.append('<li><a rel="noopener noreferrer nofollow" target="_blank" href="'+escape(route["discovery_url"],quote=True)+'">'+escape(label)+'</a></li>')
    return '<details><summary>'+title+'</summary><p class="note">'+note+'</p><ul>'+"".join(items)+'</ul></details>'
