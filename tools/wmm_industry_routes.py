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
    localized=read(root,"src/wmm_industry_i18n.json")
    labels=localized.get("sector_labels",{})
    if localized.get("status")!="DRAFT_TRANSLATION_PENDING_INDEPENDENT_REVIEW" or set(labels)!={s["id"] for s in sectors}:
        raise ValueError("industry localization coverage must be reviewed")
    if any(set(labels[s["id"]])!={"es","fr","ar","vi","id"} or any(not v.strip() for v in labels[s["id"]].values()) for s in sectors):
        raise ValueError("missing industry translation candidate")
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
    local_match_counts={
        iso:sum(bool(route["local_specialist_candidates"]) for route in row["industries"])
        for iso,row in out.items()
    }
    international_route_count=sum(
        bool(route["international_references"]) for row in out.values() for route in row["industries"]
    )
    route_count=len(out)*len(sectors)
    local_route_count=sum(local_match_counts.values())
    return {"schema":1,"status":"REFERENCE_ROUTING_NOT_LIVE_COLLECTION","sectors":sectors,
            "sector_labels":labels,"sector_labels_status":localized["status"],
            "international_reference_candidates":refs,"countries":out,
            "coverage":{"countries":193,"regions":23,"region_target":24,"region_pending":1,
                        "industry_count":40,"routes":route_count,"target_routes":217*40,
                        "live_verified_routes":0,
                        "local_specialist_reference_routes":local_route_count,
                        "routes_without_local_specialist_reference":route_count-local_route_count,
                        "international_reference_routes":international_route_count,
                        "country_local_specialist_route_counts":local_match_counts}}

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
    # These are language-localized discovery *links*. They are neither
    # authenticated collectors nor country-specific, verified industry facts.
    ui={
        "ko":("산업별 웹 출처 및 검색","40개 산업군의 조사 경로입니다. 실제 자동 수집이나 사실 검증 완료를 의미하지 않습니다."),
        "en":("Industry source discovery","40 industry discovery links. Not a live data feed or verified country-sector coverage."),
        "es":("Fuentes por sector y búsqueda","40 enlaces de investigación sectorial. No son datos recopilados en tiempo real ni información verificada por país."),
        "fr":("Sources par secteur et recherche","40 liens de recherche sectorielle. Ils ne constituent ni une collecte en direct ni une couverture nationale vérifiée."),
        "ar":("مصادر المعلومات والبحث حسب القطاع","٤٠ رابطًا للبحث حسب القطاع. لا تعني جمع بيانات مباشرًا أو معلومات قطاعية موثقة لكل بلد."),
        "vi":("Nguồn thông tin và tìm kiếm theo ngành","40 liên kết tra cứu theo ngành. Đây không phải nguồn dữ liệu thu thập trực tiếp hoặc thông tin đã xác minh theo quốc gia."),
        "id":("Sumber dan pencarian per sektor","40 tautan penelusuran sektor. Ini bukan pengumpulan data langsung atau cakupan negara-sektor yang telah diverifikasi."),
    }
    if lang not in ui: lang="en"
    title,note=ui[lang]
    labels=catalog.get("sector_labels") or {}
    legend={
        "ko":("현지 기관 후보","국제기관 참고","현지 전문기관 후보 미확인"),
        "en":("Local source candidates","International references","No matching local specialist yet"),
        "es":("Fuentes locales candidatas","Referencias internacionales","Aún sin fuente local especializada"),
        "fr":("Sources locales candidates","Références internationales","Pas encore de source locale spécialisée"),
        "ar":("مصادر محلية مرشحة","مراجع دولية","لم يُحدَّد مصدر محلي متخصص بعد"),
        "vi":("Nguồn địa phương tham khảo","Nguồn tham khảo quốc tế","Chưa tìm thấy nguồn chuyên ngành địa phương"),
        "id":("Kandidat sumber lokal","Referensi internasional","Belum ada sumber lokal khusus yang teridentifikasi"),
    }[lang]
    row=catalog["countries"][iso]
    refmap=catalog["international_reference_candidates"]
    items=[]
    for sector,route in zip(catalog["sectors"],row["industries"]):
        translated=sector["ko" if lang=="ko" else "en"] if lang in ("ko","en") else labels.get(sector["id"],{}).get(lang,sector["en"])
        discover='<a rel="noopener noreferrer nofollow" target="_blank" href="'+escape(route["discovery_url"],quote=True)+'">'+escape(translated)+'</a>'
        # Show the real mapped source candidates, rather than forcing users
        # to use a generic Google discovery query for every sector.
        candidates=[]
        for index in route["local_specialist_candidates"][:5]:
            if not isinstance(index,int) or not 0<=index<len(row["local_references"]):
                continue
            src=row["local_references"][index]
            if safe_https(src["url"]):
                candidates.append('<a rel="noopener noreferrer nofollow" target="_blank" href="'+escape(src["url"],quote=True)+'">'+escape(src["name"])+'</a>')
        intl=[]
        for org in route["international_references"][:5]:
            target=refmap.get(org)
            if isinstance(target,str) and safe_https(target):
                intl.append('<a rel="noopener noreferrer nofollow" target="_blank" href="'+escape(target,quote=True)+'">'+escape(org)+'</a>')
        extra='<span class="note"> · '+escape(legend[0])+": "+(", ".join(candidates) if candidates else escape(legend[2]))
        if intl:
            extra+=' · '+escape(legend[1])+": "+", ".join(intl)
        extra+="</span>"
        items.append('<li>'+discover+extra+'</li>')
    direction=' dir="rtl"' if lang=="ar" else ""
    return '<details lang="'+lang+'"'+direction+'><summary>'+escape(title)+'</summary><p class="note">'+escape(note)+'</p><ul>'+"".join(items)+"</ul></details>"
