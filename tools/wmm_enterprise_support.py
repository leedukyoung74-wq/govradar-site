"""Global enterprise-support directory. No search result is treated as a verified agency.
Existing source evidence is preserved. New regions inherit the same role requirements,
never the parent state's eligibility. All collection permissions remain untested.
"""
import json,re,html
from pathlib import Path
from urllib.parse import urlencode
from government_business_sites import load_directory,safe_https,key
def read(root,path):
    return json.loads((root/path).read_text(encoding="utf-8"))

# Conservative role inference, always candidate; do not equate an investment
# promotion agency with a venture fund or a general support portal with grants.
PATTERNS={
    "procurement":r"\b(procurement|tenders?|e-procurement)\b",
    "sme_policy":r"\bministry of (small|micro|smes|msme)",
    "sme_agency":r"\b(small business|small and medium enterprises|msme|sme development)\b",
    "grant":r"\b(grants?|subsidies|subsidy)\b",
    "startup":r"\b(start-?ups?|entrepreneurship|entrepreneurial development)\b",
    "venture":r"\bventure (capital|fund|investment)\b",
    "policy_finance":r"\b(development bank|policy financ|development finance)\b",
    "guarantee":r"\b(credit guarantee|loan guarantee|guarantee fund)\b",
    "innovation":r"\b(innovation|research and development|r&d)\b",
    "incubator":r"\b(incubat\w*|accelerat\w*)\b",
    "export":r"\b(export promotion|export development|export support)\b",
    "investment":r"\b(investment promotion|investment support|invest in)\b",
    "registration":r"\b(company register|business registration|companies register)\b",
    "chamber":r"\bchamber of commerce\b",
    "regional_support":r"\b(regional business support|regional development)\b",
}
def make(root):
    root=Path(root)
    meta=read(root,"src/countries_meta.json")
    regions=read(root,"src/regions.json")
    national={r["iso"] for r in meta}; region={r["iso"] for r in regions}
    if len(national)!=193 or len(national)!=len(meta) or len(region)!=len(regions) or national&region:
        raise ValueError("invalid geography catalogue")
    if any(r["parent"] not in national for r in regions): raise ValueError("invalid parent")
    conf=read(root,"src/wmm_enterprise_support.json")
    roles={r["id"]:r for r in conf["roles"]}
    if set(roles)!=set(PATTERNS): raise ValueError("invalid role catalogue")
    existing,_=load_directory(root)
    territorial=read(root,"src/territory_official_sources.json")["territories"]
    out={}
    for geo in meta+regions:
        iso=geo["iso"]; is_region=iso in region
        rows={}
        def add(name,url,scope,status,evidence,reviewed,matched,confirmed):
            if not safe_https(url): return
            k=key(url)
            src=rows.setdefault(k,{"name":name,"url":url,"authority_scope":scope,"evidence_url":evidence,
                 "reviewed_on":reviewed,"source_status":status,"role_evidence":{},"collector_status":"NOT_LIVE_TESTED"})
            # Parent-only sources cannot count towards local confirmed coverage.
            for role in matched:
                if role not in roles: raise ValueError("unknown role")
                state="ROLE_REVIEWED" if confirmed and scope in ("national","local") else "ROLE_CANDIDATE"
                if src["role_evidence"].get(role)!="ROLE_REVIEWED":
                    src["role_evidence"][role]=state
            if confirmed:
                src.update(name=name,url=url,source_status=status,evidence_url=evidence,reviewed_on=reviewed)
        if not is_region:
            for row in existing[iso]:
                name=row["name_en"]; category=row["category"]; primary=row["verification"]=="official_primary"
                infer=[r for r,p in PATTERNS.items() if re.search(p,name,re.I)]
                add(name,row["url"],"national",row["verification"],row.get("evidence_url",""),row.get("verified_on",""),infer,False)
                if primary and category in ("procurement","investment"):
                    add(name,row["url"],"national",row["verification"],row.get("evidence_url",""),row.get("verified_on",""),[category],True)
        else:
            for row in territorial.get(iso,{}).get("government_business",[]):
                name=row["name"]
                infer=[r for r,p in PATTERNS.items() if re.search(p,name,re.I)]
                add(name,row["url"],row.get("authority_scope","unknown"),row["verification"],row.get("evidence_url",""),"",infer,False)
        for row in conf["entries"]:
            if row["geo"] not in national|region: raise ValueError("unknown entry geography")
            if row["geo"]!=iso: continue
            if row["review_status"]!="OFFICIAL_PAGE_ROLE_REVIEWED" or not safe_https(row["evidence_url"]) or not safe_https(row["url"]):
                raise ValueError("invalid reviewed entry")
            add(row["name"],row["url"],row["authority_scope"],row["review_status"],row["evidence_url"],row["reviewed_on"],row["roles"],True)
        sources=list(rows.values()); cells={}
        for rid,r in roles.items():
            confirmed=[i for i,x in enumerate(sources) if x["role_evidence"].get(rid)=="ROLE_REVIEWED"]
            candidate=[i for i,x in enumerate(sources) if x["role_evidence"].get(rid)=="ROLE_CANDIDATE"]
            cells[rid]={"reviewed":confirmed,"candidate":candidate,
                "status":"REFERENCE_REVIEWED" if confirmed else "CANDIDATE_REVIEW_REQUIRED" if candidate else "MISSING",
                "discovery_url":"https://www.google.com/search?"+urlencode({"q":geo["en"]+" "+r["query"]})}
        out[iso]={"ko":geo["ko"],"en":geo["en"],"kind":"region" if is_region else "country","parent":geo.get("parent"),"sources":sources,"roles":cells}
    slots=[r for g in out.values() for r in g["roles"].values()]
    coverage={"countries":len(national),"regions":len(region),"role_count":len(roles),"role_slots":len(slots),
              "reviewed_slots":sum(r["status"]=="REFERENCE_REVIEWED" for r in slots),
              "candidate_only_slots":sum(r["status"]=="CANDIDATE_REVIEW_REQUIRED" for r in slots),
              "missing_slots":sum(r["status"]=="MISSING" for r in slots),
              "live_verified_slots":0,"source_records":sum(len(g["sources"]) for g in out.values())}
    return {"schema":1,"status":"REFERENCE_DIRECTORY_NOT_LIVE_COLLECTION","roles":conf["roles"],"countries":out,
            "coverage":coverage,"research_directories":conf["research_directories"],
            "review_queue":[{"geo":iso,"role":rid,"status":cell["status"],"discovery_url":cell["discovery_url"]} for iso,g in out.items() for rid,cell in g["roles"].items() if cell["status"]!="REFERENCE_REVIEWED"]}
def render(catalog,iso,lang):
    row=catalog["countries"].get(iso)
    if not row:return ""
    e=lambda x:html.escape(str(x),quote=True)
    ko=lang=="ko"
    ui={"ko":("정부·중소기업·창업 지원기관","공식 역할 확인 링크와 미검증 후보를 구분합니다. 실시간 수집 또는 지원 자격 확인은 아닙니다.","공식 역할 확인","후보","추가 조사"),
        "en":("Government SME and startup support","Reviewed roles and unverified candidates are separate. Not live collection or eligibility confirmation.","Reviewed role","Candidate","Research"),
        "es":("Apoyo público a pymes y empresas emergentes","Referencias revisadas y candidatos separados; no confirma la recopilación ni la elegibilidad.","Revisado","Candidato","Investigar"),
        "fr":("Soutien public aux PME et jeunes entreprises","Références examinées et candidates distinctes ; ni collecte directe ni éligibilité confirmée.","Examiné","Candidat","Rechercher"),
        "ar":("الدعم الحكومي للمشروعات الصغيرة والناشئة","مراجع مدروسة ومصادر مرشحة منفصلة؛ لا يؤكد الجمع المباشر أو الأهلية.","مراجع","مرشح","بحث"),
        "vi":("Hỗ trợ doanh nghiệp nhỏ và khởi nghiệp","Phân biệt nguồn đã xem xét và nguồn ứng viên; không xác nhận thu thập trực tiếp hoặc điều kiện.","Đã xem xét","Ứng viên","Tra cứu"),
        "id":("Dukungan pemerintah untuk UMKM dan startup","Referensi ditinjau terpisah dari kandidat; bukan konfirmasi pengumpulan langsung atau kelayakan.","Ditinjau","Kandidat","Telusuri")}
    heading,note,reviewed,candidate,research=ui.get(lang,ui["en"])
    lines=['<details><summary>'+e(heading)+'</summary><p class="note">'+e(note)+'</p><ul>']
    for role in catalog["roles"]:
        c=row["roles"][role["id"]]
        links=[]
        for state,label in (("reviewed",reviewed),("candidate",candidate)):
            for i in c[state]:
                src=row["sources"][i]
                links.append('<a target="_blank" rel="noopener noreferrer nofollow" href="'+e(src["url"])+'">'+e(src["name"])+'</a> ('+e(label)+')')
        links.append('<a target="_blank" rel="noopener noreferrer nofollow" href="'+e(c["discovery_url"])+'">'+e(research)+'</a>')
        lines.append('<li><b>'+e(role["ko"] if ko else role["en"])+'</b> · '+" · ".join(links)+'</li>')
    return "".join(lines)+"</ul></details>"
