"""Korea-centered diplomatic discovery registry, not accreditation or partnership.
All public entries are official institutional reference pages; no personal contacts.
A missing entry does not imply absence of diplomatic relations.
"""
import json,html
from pathlib import Path
from urllib.parse import urlencode
from government_business_sites import safe_https

def read(root,path):
    return json.loads((root/path).read_text(encoding="utf8"))

def make(root):
    root=Path(root)
    national=read(root,"src/countries_meta.json")
    regions=read(root,"src/regions.json")
    codes={r["iso"] for r in national}
    if len(codes)!=193 or len(national)!=193 or len({r["iso"] for r in national+regions})!=len(national)+len(regions):
        raise ValueError("invalid geography registry")
    if any(r.get("parent") not in codes for r in regions): raise ValueError("invalid region parent")
    conf=read(root,"src/wmm_diplomatic_network.json")
    if conf["schema"]!=1 or any(conf["policy"].values()): raise ValueError("unsafe directory policy")
    dirs={r["id"]:r for r in conf["directories"]}
    if len(dirs)!=len(conf["directories"]) or any(not safe_https(r["url"]) for r in dirs.values()):
        raise ValueError("invalid directory reference")
    out={}
    roles={"outbound":"대한민국 재외공관","inbound":"주한 외국공관","trade":"경제통상·무역관","foreign_ministry":"외교부·관할기관"}
    for geo in national+regions:
        iso=geo["iso"]
        cells={k:{"status":"NOT_YET_REVIEWED","references":[]} for k in roles}
        if iso=="KR":
            cells["outbound"]["status"]="DOMESTIC_SCOPE"
            cells["inbound"]["status"]="DOMESTIC_SCOPE"
        out[iso]={"name_ko":geo["ko"],"name_en":geo["en"],"kind":"region" if "parent" in geo else "country",
                  "parent":geo.get("parent"),"roles":cells,
                  "directory_refs":["KR_MOFA_OUTBOUND","KR_MOFA_INBOUND","KR_MOFA_RELATIONS","KR_KOTRA"],
                  "discovery_query":"https://www.google.com/search?"+urlencode({"q":geo["en"]+" Korea official embassy consulate trade mission jurisdiction"}),
                  "partnership":"NOT_ESTABLISHED"}
    seen=set()
    for r in conf["missions"]:
        iso=r["geo"]
        if (iso not in out or iso=="KR" or not safe_https(r["url"]) or not safe_https(r["evidence_url"]) or
            r["review_status"]!="OFFICIAL_FUNCTION_PAGE_REFERENCE" or
            r["relationship"]!="NO_WMM_RELATIONSHIP_ESTABLISHED" or r["contact_status"]!="DIRECT_CONTACT_NOT_TESTED"):
            raise ValueError("invalid diplomatic evidence")
        if r["direction"]=="KR_OUTBOUND" and (r["sending"],r["host"])==("KR",iso):
            role="outbound"
        elif r["direction"]=="KR_INBOUND" and (r["sending"],r["host"])==(iso,"KR"):
            role="inbound"
        else: raise ValueError("wrong diplomatic direction")
        k=(iso,r["url"])
        if k in seen: raise ValueError("duplicate reference")
        seen.add(k)
        # A trade office is not a diplomatic mission.
        target=[role] if r["type"] in ("embassy","consulate","high_commission","representative_office") else []
        if "economy_trade" in r["functions"] or r["type"]=="trade_office": target.append("trade")
        for key in target:
            out[iso]["roles"][key]["references"].append(r)
            out[iso]["roles"][key]["status"]="OFFICIAL_REFERENCE_REVIEWED"
    cells=[r for row in out.values() for r in row["roles"].values()]
    return {"schema":1,"status":"DIPLOMATIC_DIRECTORY_NOT_PARTNERSHIP_OR_LIVE_FEED","countries":out,
            "roles":roles,"directories":dirs,"coverage":{"countries":len(national),"regions":len(regions),
            "geographies":len(out),"role_slots":len(cells),"reference_pages":len(seen),
            "reviewed_slots":sum(r["status"]=="OFFICIAL_REFERENCE_REVIEWED" for r in cells),
            "not_yet_reviewed_slots":sum(r["status"]=="NOT_YET_REVIEWED" for r in cells),
            "domestic_scope_slots":sum(r["status"]=="DOMESTIC_SCOPE" for r in cells),
            "partnerships_established":0,"live_collectors_verified":0},
            "review_queue":[{"geo":iso,"role":k} for iso,row in out.items() for k,r in row["roles"].items() if r["status"]=="NOT_YET_REVIEWED"]}

def render(catalog,iso,lang):
    row=catalog["countries"].get(iso)
    if not row:return ""
    ko=lang=="ko"; e=lambda x:html.escape(str(x),quote=True)
    title="외교·경제통상 정보원" if ko else "Diplomatic and trade information"
    note="공식 참고 정보이며 WMM과의 협력·보증을 의미하지 않습니다. 공관 설치·관할은 공식 원문에서 확인하십시오." if ko else "Official references only; no WMM affiliation or endorsement. Confirm mission status and jurisdiction with the original authority."
    links=[]
    for cell in row["roles"].values():
        for r in cell["references"]:
            if r["url"] not in [x[0] for x in links]: links.append((r["url"],r["name"]))
    for k in row["directory_refs"]:
        d=catalog["directories"][k];links.append((d["url"],d["name"]))
    return '<details><summary>'+e(title)+'</summary><p class="note">'+e(note)+'</p><ul>'+"".join('<li><a target="_blank" rel="noopener noreferrer nofollow" href="'+e(u)+'">'+e(n)+'</a></li>' for u,n in links)+'</ul></details>'
