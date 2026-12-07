#!/usr/bin/env python3
"""Build the public GOV RADAR static site.

Input : export/countries/*.json   (ArtifactData export of the radar's "countries" collection)
Output: dist/                      (deploy as-is to Cloudflare Pages / Vercel / any static host)

Usage : python3 build.py [--base https://radar.wmm-hoa.com]
"""
import json, glob, os, re, sys, shutil, html, unicodedata, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from i18n import LANGS, LANG_NAME, RTL, T, INDUSTRIES, X
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools")); import orgs as ORGS   # shared 'three entities' showcase
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from i18n2 import AT, NAV, MENU, PREP_T, LANG_SHORT, PLANS, PLAN_NOTE
CT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "content.json"), encoding="utf8"))
RX = {
 "ko": dict(rg_h="자치·특별 지역", rg_p="국가 안에서 자체 의회·예산·법을 가진 지역입니다. 중앙정부와 별도로 사업·입찰을 냅니다.", rg_parent="소속 국가", rg_stat="자치 지위·권한", rg_wait="이 지역 자료는 평일 아침 점검 때 차례로 채워집니다.",
   rgt=dict(auto="자치지역", special="특별자치", sar="특별행정구", dev="자치정부", terr="해외 자치령", defacto="사실상 독립"),
   rs=dict(capital="수도", established="설립", law="근거법", government="정부 형태", powers="지역 권한", reserved="중앙정부 권한", next="다음 일정")),
 "en": dict(rg_h="Autonomous & special regions", rg_p="Regions with their own parliament, budget and laws. They run projects and tenders separately from the national government.", rg_parent="Country", rg_stat="Autonomy & powers", rg_wait="This region is filled in during the weekday morning update.",
   rgt=dict(auto="Autonomous region", special="Special autonomy", sar="Special admin. region", dev="Devolved government", terr="Overseas territory", defacto="De facto state"),
   rs=dict(capital="Capital", established="Established", law="Legal basis", government="Government", powers="Regional powers", reserved="Reserved to national govt", next="Next milestone")),
}
for _k, _v in RX.items(): X.setdefault(_k, {}).update(_v)
def tx(L, k): return X.get(L, {}).get(k) or X["en"][k]

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC, OUT = os.path.join(ROOT, "src"), os.path.join(ROOT, "dist")
BASE = "https://radar.wmm-hoa.com"
if "--base" in sys.argv: BASE = sys.argv[sys.argv.index("--base") + 1].rstrip("/")
TODAY = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")
FLAGCSS = "https://cdn.jsdelivr.net/npm/flag-icons@7.2.3/css/flag-icons.min.css"

e = lambda s: html.escape(str(s if s is not None else ""), quote=True)
def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

META = json.load(open(os.path.join(SRC, "countries_meta.json"), encoding="utf8"))
NAMES = json.load(open(os.path.join(SRC, "names.json"), encoding="utf8"))
BY = {c["iso"]: c for c in META}
for c in META: c["slug"] = slug(c["en"])
DATA = {}
for f in glob.glob(os.path.join(ROOT, "export", "countries", "*.json")):
    j = json.load(open(f, encoding="utf8")); d = j.get("data", j); iso = j.get("id") or os.path.basename(f)[:2]
    if iso in BY: DATA[iso] = d
# Owner-requested event list (src/events_extra.json), merged so the country rotation cannot overwrite it
for _x in json.load(open(os.path.join(ROOT, "src", "events_extra.json"), encoding="utf8"))["items"]:
    _x = dict(_x); _iso = _x.pop("iso"); _cen = _x.pop("city_en", None)
    if _iso not in BY: continue
    _d = DATA.setdefault(_iso, {})
    _evs = _d.setdefault("events", [])
    if any((v.get("title") == _x["title"]) for v in _evs if isinstance(v, dict)): continue
    _evs.append(_x)
    if isinstance(_d.get("en"), dict) and isinstance(_d["en"].get("events"), list):
        _d["en"]["events"].append({**_x, "title": _x.get("title_en") or _x["title"], "org": {"현지 주최": "Local organiser"}.get(_x["org"], _x["org"]), "city": _cen or _x.get("city")})

# Korean pages: show Korean names for tender titles, buyers and agencies kept in the original language.
# The English (and other-language) pages keep the original, so copy it into d["en"] first when missing.
import copy as _copy
_KO = json.load(open(os.path.join(SRC, "ko_names.json"), encoding="utf8"))
for _d in DATA.values():
    _en = _d.setdefault("en", {})
    for _k, _fs in (("tenders", ("title", "buyer")), ("projects", ("title", "ministry")), ("oda", ("title", "agency")), ("krsupport", ("title", "org")), ("events", ("title", "org"))):
        _lst = _d.get(_k)
        if not isinstance(_lst, list): continue
        if _k not in _en: _en[_k] = _copy.deepcopy(_lst)
        for _x in _lst:
            if isinstance(_x, dict):
                for _f in _fs:
                    if isinstance(_x.get(_f), str) and _x[_f] in _KO: _x[_f] = _KO[_x[_f]]
    _g = _d.get("gov")
    if isinstance(_g, dict) and _g.get("title") in _KO:
        _en.setdefault("gov", {}).setdefault("title", _g["title"]); _g["title"] = _KO[_g["title"]]

REGS = json.load(open(os.path.join(SRC, "regions.json"), encoding="utf8"))
for x in REGS:
    p = BY[x["parent"]]
    BY[x["iso"]] = {**x, "r": p["r"], "cw": False, "reg": True, "slug": p["slug"] + "/" + slug(x["en"].split(" (")[0])}
    NAMES[x["iso"]] = {"ko": x["ko"], "en": x["en"]}
for f in glob.glob(os.path.join(ROOT, "export", "regions", "*.json")):
    j = json.load(open(f, encoding="utf8")); d = j.get("data", j); code = j.get("id") or os.path.basename(f)[:-5]
    if code in BY: DATA[code] = d
# Preserve the external region export as authoritative; source-verified BARMM
# is used only if its separate export record has not yet arrived.
if "PH-BARMM" not in DATA:
    from regions_20261114 import D as _region_research
    if "PH-BARMM" in _region_research:
        DATA["PH-BARMM"] = _region_research["PH-BARMM"]
# --- translated country content (es/fr/ar/vi/id), merged over en by index ---
def _merge_tr(base, tr):
    if isinstance(base, dict) and isinstance(tr, dict):
        out = dict(base)
        for k, v in tr.items():
            if k in base: out[k] = _merge_tr(base[k], v)
            elif isinstance(v, str) and v: out[k] = v
        return out
    if isinstance(base, list) and isinstance(tr, list):
        return [_merge_tr(b, tr[i]) if i < len(tr) else b for i, b in enumerate(base)]
    if isinstance(base, str) and isinstance(tr, str) and tr.strip(): return tr
    return base
TRDIR = os.path.join(SRC, "i18n_data")
for _L in ("es", "fr", "ar", "vi", "id"):
    for f in glob.glob(os.path.join(TRDIR, _L, "*.json")):
        iso = os.path.basename(f)[:-5]
        d = DATA.get(iso)
        if not d or not d.get("en"): continue
        try: tr = json.load(open(f, encoding="utf8"))
        except Exception: continue
        if isinstance(tr, dict) and iso in tr and len(tr) == 1: tr = tr[iso]
        m = {k: _merge_tr(d["en"].get(k), v) for k, v in tr.items() if k in d["en"]}
        d.setdefault("i18n", {}).setdefault(_L, {}).update(m)
def is_reg(iso): return bool(BY.get(iso, {}).get("reg"))
def regs_of(p): return [x for x in REGS if x["parent"] == p]

def nm(iso, L): return NAMES.get(iso, {}).get(L) or BY[iso]["en"]
def done(iso): return bool(DATA.get(iso, {}).get("agenda"))
def G(d, k, L):
    """Field in the viewer's language: ko -> base; others -> i18n[L] -> en -> base."""
    if not d: return None
    if L == "ko": return d.get(k)
    v = (d.get("i18n") or {}).get(L, {}).get(k)
    if v: return v
    v = (d.get("en") or {}).get(k)
    if v not in (None, [], ""): return v
    return _scrub(d.get(k))
_HANG = re.compile(r"[가-힣]")
def _scrub(v):
    """Non-Korean pages: when a field has no translation, never show the Korean original."""
    if isinstance(v, str): return "" if _HANG.search(v) else v
    if isinstance(v, list):
        out = []
        for x in v:
            y = _scrub(x)
            if y in ("", None, {}, []): continue
            if isinstance(y, dict) and isinstance(x, dict) and x.get("title") and not y.get("title"): continue
            out.append(y)
        return out
    if isinstance(v, dict): return {k: _scrub(x) for k, x in v.items()}
    return v
def _asof(d, L):
    a = d.get("asof") or ""
    if L == "ko" or not _HANG.search(a): return a
    a2 = (d.get("en") or {}).get("asof") or ""
    if a2: return a2
    m = re.findall(r"\d{4}-\d{2}(?:-\d{2})?", a)
    return max(m) if m else ""
def _stl(title, url, L):
    """Source title for the viewer; Korean-only titles show the site's domain on non-Korean pages."""
    title = str(title or url or "")
    if L != "ko" and _HANG.search(title):
        if title in STE.T: return STE.T[title]
        from urllib.parse import urlparse
        h = urlparse(str(url or "")).netloc.replace("www.", "")
        return h or title
    return title
def risk_txt(d, L):
    r = d.get("risk") or {}
    if L != "ko" and d.get("risk_en"): r = {**r, **d["risk_en"]}
    return r
def url(L, iso=None): return f"/{L}/" + (f"{BY[iso]['slug']}/" if iso else "")
def flag(iso, cls=""):
    b = BY.get(iso) or {}
    if b.get("reg"): iso = b.get("f") or b["parent"]
    return f'<span class="fi fi-{iso.lower()} {cls}" aria-hidden="true"></span>'
def lvl(iso):
    r = (DATA.get(iso) or {}).get("risk") or {}
    return r.get("level") if r.get("level") in ("high", "medium", "low") else None

JSVM = '<script src="https://cdn.jsdelivr.net/npm/jsvectormap@1.5.3/dist/js/jsvectormap.min.js" defer></script><script src="https://cdn.jsdelivr.net/npm/jsvectormap@1.5.3/dist/maps/world.js" defer></script>'
# ---------------------------------------------------------------- layout
FONTLINK = {
 "ar": "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@300;400;600;700&display=swap",
 "vi": "https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@300;400;600;700&display=swap",
}
# en/es/fr/id use the house font (WMM Nexon) only; vi/ar keep a fallback for glyphs Nexon lacks
from subnav import navgroups as _navgroups, NAVCSS as _NAVCSS, SITECSS as _SITECSS, CTA as _CTA, toc_post as _toc_post, subnav as _subnav, gvhdr_js as _gvhdr_js, SUBCSS as _SUBCSS, group_of as _group_of
def navhtml(L):
    return _navgroups(L, NAV)
def navhtml_act(L, path):
    g, _ = _group_of(path)
    return _navgroups(L, NAV, g)
_GATE = r"""<script>(function(){try{var q=location.search,a=(q.match(/[?&]auth=(login|signup|reset)/)||[])[1];if(a){document.addEventListener("DOMContentLoaded",function(){window.WMMAuth&&WMMAuth.open(a)});return}if(/[?&]stay=/.test(q)||/(access_token|confirmation_token|recovery_token|invite_token|error_description)=/.test(location.hash)||!/^\/((ko|en|es|fr|ar|vi|id)\/)?(index\.html)?$/.test(location.pathname))return;if(localStorage.getItem("wmm.auth.v1")||localStorage.getItem("gv_code"))return}catch(e){return}var l=document.documentElement.lang||"ko";if(["ko","en","es","fr","ar","vi","id"].indexOf(l)<0)l="en";location.replace("/map/"+(l==="ko"?"":l+"/"))})();</script>"""
def _open_first(x):
    """입찰 미리보기: 열린 입찰을 마감 가까운 순으로 먼저, 마감된 건은 뒤로 (2026-11-22)."""
    dl = str((x or {}).get("deadline") or "") if isinstance(x, dict) else ""
    ok = bool(re.match(r"\d{4}-\d{2}-\d{2}$", dl))
    past = ok and dl < TODAY
    return (past, (dl if ok else "9999") if not past else "".join(chr(255 - ord(ch)) for ch in dl))
def head(L, title, desc, path, alt_paths, extra=""):
    t = T[L]
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{BASE}{p}">' for l, p in alt_paths.items())
    alts += f'<link rel="alternate" hreflang="x-default" href="{BASE}{alt_paths.get("en", path)}">'
    return f"""<!doctype html><html lang="{L}" dir="{'rtl' if L in RTL else 'ltr'}"><head>{_GATE}
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE}{path}">{alts}
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE}{path}"><meta property="og:image" content="{BASE}/assets/og.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0a0a0a"><link rel="icon" href="/assets/mark.png"><link rel="apple-touch-icon" href="/assets/mark.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>{f'<link rel="stylesheet" href="{FONTLINK[L]}">' if L in FONTLINK else ''}
<link rel="stylesheet" href="{FLAGCSS}"><link rel="stylesheet" href="/assets/site.css">
<link rel="alternate" type="application/rss+xml" title="GOV RADAR" href="/feeds/{L if L in ('ko','en') else 'en'}/all.xml">
{extra}
<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token":"57b3c9c0155f448bb4697880e474765e"}}'></script><!-- End Cloudflare Web Analytics --></head><body>
<header class="nav"><div class="in">
<a class="brand" href="/{L}/"><img src="/assets/logo-h.webp" alt="GOV RADAR" width="132" height="44"></a>
<nav class="links" id="navlinks">{navhtml_act(L, path)}</nav>
<div class="navr"><label class="langw"><span class="lcode">{LANG_SHORT[L]}</span><select class="langsel" aria-label="{e(t['lang'])}" onchange="gvLang(this)">{''.join(f'<option value="{e(p)}" data-l="{l}" {"selected" if l==L else ""}>{LANG_NAME[l]}</option>' for l,p in alt_paths.items())}</select></label>
<a class="navcta" href="/{L}/?stay=1#solutions">{e(_CTA[L])}</a><button class="btn sm" id="loginbtn">{e(AT[L]['login'])}</button>
<button class="burger" id="burger" aria-label="{e(MENU[L])}" aria-expanded="false" aria-controls="navlinks"><span></span><span></span><span></span></button></div>
</div></header><script>(function(){{var h=document.querySelector("header.nav"),l=document.getElementById("navlinks");if(!h||!l)return;function fit(){{h.classList.remove("tight","compact");if(innerWidth<=1020)return;if(l.scrollWidth>l.clientWidth+1){{h.classList.add("tight");if(l.scrollWidth>l.clientWidth+1)h.classList.add("compact")}}}}fit();addEventListener("resize",fit);if(document.fonts)document.fonts.ready.then(fit);function sn(){{var n=document.querySelector(".subnav");if(n)n.classList.toggle("multi",n.offsetHeight>52)}}addEventListener("DOMContentLoaded",sn);addEventListener("resize",sn);if(document.fonts)document.fonts.ready.then(sn)}})()</script><!--SUBNAV-->{_subnav(L, path)}<!--/SUBNAV-->{prepbar(L) if path.endswith("/prepare/") else ""}<main>"""

STOVE_SAFE_BY_LANG = {
    "ko": "캠핑용 버너는 실외에서만 사용하세요. 실내·차고·텐트에서는 환기하더라도 사용하지 마세요.",
    "en": "Camping fuel stoves: outdoors only, never indoors, in garages or tents, even with ventilation.",
    "es": "Cocinas portátiles de camping: solo al aire libre, nunca en casa, garaje ni tienda, aunque haya ventilación.",
    "fr": "Réchauds de camping : uniquement à l’extérieur, jamais dans une habitation, un garage ou une tente, même ventilés.",
    "ar": "مواقد التخييم: للاستخدام خارج المباني فقط، وليس داخل المنازل أو المرائب أو الخيام حتى مع التهوية.",
    "vi": "Bếp dã ngoại chỉ dùng ngoài trời; không dùng trong nhà, ga-ra hoặc lều kể cả khi có thông gió.",
    "id": "Kompor camping hanya untuk luar ruangan; jangan gunakan di dalam rumah, garasi atau tenda meski ada ventilasi.",
}

def _safe_prep_item(L, scenario, index, item):
    # This blackout quick panel is shown on the public /prepare/ route.
    # Never reintroduce the old claim that ventilation makes camp stoves safe indoors.
    return STOVE_SAFE_BY_LANG[L] if scenario["id"] == "blackout" and index == 2 else item

def prepbar(L):
    lk = "ko" if L == "ko" else "en"
    nm_ = lambda x: (PREP_T.get(L) or {}).get(x["id"]) or x[lk]
    chips = "".join(f'<button data-pp="{x["id"]}">{e(nm_(x))}</button>' for x in CT["prep"]["scenarios"])
    panels = "".join(f'<div class="pp" data-pp="{x["id"]}" hidden><h3>{e(x[lk])}</h3><ul>{"".join(f"<li>{e(_safe_prep_item(L, x, j, item))}</li>" for j, item in enumerate(x[lk+"_items"]))}</ul></div>' for x in CT["prep"]["scenarios"])
    src = "".join(f'<li><a href="{e(z["url"])}" target="_blank" rel="noopener">{e(_stl(z["title"], z["url"], L))}</a></li>' for z in CT["prep"]["sources"])
    return f'''<div class="prepbar"><div class="in"><b>{e(tx(L,"prep_t"))}</b><a class="pkit" href="/{L}/prepare/">{ {"ko":"비축 키트","en":"Stockpile kit","es":"Kit de reservas","fr":"Kit de réserves","ar":"حقيبة الطوارئ","vi":"Bộ dự trữ","id":"Kit persediaan"}[L] }</a><div class="pchips">{chips}</div><span class="tick" id="htick"></span></div></div>
<div class="preppanel" id="preppanel" hidden><div class="in"><div>{panels}</div><div><p class="note">{e(tx(L,"prep_src"))}</p><ul class="src">{src}</ul><button class="btn sm" id="pp-x">×</button></div></div></div>'''

FOOTCOLS = {
 "ko": [("서비스", [("#map", "나라 찾기"), ("mdb/", "입찰·사업"), ("conflict/", "세계 상황판"), ("ready/", "재난 대비센터"), ("prepare/", "가정 비축 키트"), ("pricing/", "요금·회원"), ("member/", "분석 회원 열람"), ("sample/", "샘플 브리프")]),
        ("함께하기", [("solutions/", "진출 지원"), ("pricing/?p=partner#order", "프로젝트 파트너십"), ("notices/", "본사 프로젝트"), ("gcsme/", "GCSME 회원"), ("partners/", "파트너 프로그램"), ("individuals/", "개인 참여")]),
        ("믿고 쓰는 법", [("how/", "서비스 진행 방식"), ("verify/", "검증 원칙"), ("contracts/", "계약서"), ("feeds/", "업종별 피드(RSS)"), ("embed/", "레이더 넣기")]),
        ("약관", [("legal/terms/", "이용약관"), ("legal/privacy/", "개인정보 처리방침"), ("legal/refund/", "환불 정책"), ("legal/disclaimer/", "면책 안내")])],
 "en": [("Service", [("#map", "Countries"), ("mdb/", "Tenders"), ("conflict/", "World watch"), ("ready/", "Preparedness centre"), ("prepare/", "Stockpile kit"), ("pricing/", "Pricing"), ("member/", "Member access"), ("sample/", "Sample brief")]),
        ("Work with us", [("solutions/", "Go global"), ("pricing/?p=partner#order", "Project partnership"), ("notices/", "HQ projects"), ("gcsme/", "GCSME members"), ("partners/", "Partner programme"), ("individuals/", "For individuals")]),
        ("Trust", [("how/", "How it works"), ("verify/", "Verification principles"), ("contracts/", "Contracts"), ("feeds/", "Sector feeds (RSS)"), ("embed/", "Embed the radar")]),
        ("Legal", [("legal/terms/", "Terms"), ("legal/privacy/", "Privacy"), ("legal/refund/", "Refunds"), ("legal/disclaimer/", "Disclaimer")])],
}
def footcols(L):
    cols = FOOTCOLS.get(L) or FOOTCOLS["en"]
    return '<div class="fcols">' + "".join(f'<div><h4>{e(h)}</h4>' + "".join(f'<a href="/{L}/{p}">{e(t)}</a>' for p, t in items) + "</div>" for h, items in cols) + "</div>\n"
def foot(L):
    t = T[L]
    return f"""</main><footer><div class="in">
<div class="flogos"><a href="https://www.wmm-hoa.com" target="_blank" rel="noopener" class="flogo"><img src="/assets/wmm-logo.png" alt="{'월드메이킹멤버스 주식회사 로고' if L=='ko' else 'WORLD MAKING MEMBERS logo'}" width="52" height="52" class="wmm"><span><b>{'월드메이킹멤버스 주식회사' if L=='ko' else 'WORLD MAKING MEMBERS Co., Ltd.'}</b><small>{'WORLD MAKING MEMBERS' if L=='ko' else '월드메이킹멤버스 주식회사'}</small></span></a><a href="https://www.gcsme.kr" target="_blank" rel="noopener" class="flogo"><img src="/assets/gcsme-logo.jpg" alt="GCSME KOREA 로고" width="52" height="52" class="gc"><span><b>GCSME KOREA</b><small>Global &amp; Commonwealth SME Club</small></span></a><a href="https://www.gcsme.club" target="_blank" rel="noopener" class="flogo"><img src="/assets/gcsme-club.webp" alt="Global &amp; Commonwealth SME Club 로고" width="76" height="52" class="gclub"><span><b>Global &amp; Commonwealth SME Club</b><small>www.gcsme.club</small></span></a></div>
<div class="lic"><a href="https://www.ftc.go.kr/bizCommPop.do?wrkr_no=5898801039" target="_blank" rel="noopener">{e(t['biz_info'])}</a><span class="bar"></span><span>ONLINE LICENCE : {'제2024-서울서초-2185호' if L=='ko' else 'No. 2024-Seoul Seocho-2185'}</span></div>
<p class="corp">{e(t['foot_corp'])} · E-mail leedukyoung74@gmail.com</p>
<div class="sites"><a href="https://www.wmm-hoa.com" target="_blank" rel="noopener"><b>WORLD MAKING MEMBERS</b><span>www.wmm-hoa.com ↗</span></a><a href="https://www.gcsme.kr" target="_blank" rel="noopener"><b>GCSME KOREA</b><span>www.gcsme.kr ↗</span></a><a href="https://www.gcsme.club" target="_blank" rel="noopener"><b>GLOBAL &amp; COMMONWEALTH SME CLUB</b><span>www.gcsme.club ↗</span></a></div>
{footcols(L)}<p class="corp"><a href="/support/?lang={L}">{e({"ko":"고객지원·자주 묻는 질문","en":"Customer Help & FAQ","es":"Ayuda al cliente","fr":"Assistance client","ar":"مساعدة العملاء","vi":"Hỗ trợ khách hàng","id":"Bantuan pelanggan"}[L])}</a></p><p class="corp">{e(t['disc'])}</p></div></footer>
<div class="fband"><a href="https://www.wmm-hoa.com" target="_blank" rel="noopener"><img src="/assets/wmm-logo-white.png" alt="WORLD MAKING MEMBERS" width="150" height="150"></a></div>
<div class="modal" id="authm" hidden><div class="mbox"><button class="x" id="authx" aria-label="close">×</button><h3 id="auth-h">{e(AT[L]['login'])}</h3>
<p class="note" id="authsoon" hidden></p>
<button class="btn gbtn" id="auth-google" type="button" hidden><svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg> {e(AT[L]['google'])}</button>
<form id="authf" hidden novalidate>
<label id="auth-name-w" hidden>{e(AT[L]['name'])}<input id="authn" autocomplete="name"></label>
<label id="auth-email-w">{e(AT[L]['email'])}<input id="authe" type="email" required autocomplete="email"></label>
<label id="auth-pw-w">{e(AT[L]['pw'])}<input id="authp" type="password" minlength="8" autocomplete="current-password"></label>
<label id="auth-age-w" hidden>{e(AT[L]['age'])}<select id="auth-age">{''.join(f'<option value="{k}">{e(v)}</option>' for k,v in AT[L]['age_opts'])}</select></label>
<label class="chk" id="auth-terms-w" hidden><input type="checkbox" id="auth-terms"> <span>{AT[L]['terms']}</span></label>
<label class="chk" id="auth-mkt-w" hidden><input type="checkbox" id="auth-mkt"> <span>{e(AT[L]['mkt'])}</span></label>
<button class="btn pri" type="submit" id="auth-sub">{e(AT[L]['login'])}</button>
<p class="note" id="authmsg" aria-live="polite"></p><p class="note" id="auth-sw"></p></form></div></div>
<script>window.RADAR_LANG="{L}";window.RADAR_T={json.dumps(dict(members_only=t['members_only'],rl=t['rl'],ask_soon=AT[L]['ask_soon']),ensure_ascii=False)};window.RADAR_AT={json.dumps({k:v for k,v in AT[L].items() if k not in ("terms","age_opts")},ensure_ascii=False)};</script>
<script src="/assets/config.js"></script><script src="/assets/auth.js"></script><script src="/assets/site.js" defer></script></body></html>"""

def ld(obj): return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'
ORG = {"@type": "Organization", "name": "WORLD MAKING MEMBERS Co., Ltd.", "alternateName": ["월드메이킹멤버스", "WMM"], "url": "https://www.wmm-hoa.com", "logo": BASE + "/assets/emblem.png", "email": "leedukyoung74@gmail.com"}

# ---------------------------------------------------------------- country page
def lst(items, fmt):
    items = [x for x in (items or []) if x]
    return "<ul>" + "".join(fmt(x) for x in items) + "</ul>" if items else ""

# ---- moving clips of the disaster types actually recorded in a country (EM-DAT/OWID deaths 2000-2025, same data as /hazards/)
_DZ = None
def dz():
    global _DZ
    if _DZ is None:
        try:
            raw = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cf", "extra", "hazards", "data.js"), encoding="utf-8").read()
            d = json.loads(raw[raw.index("{"): raw.rindex("}") + 1]); _DZ = ({c["a2"]: c["by"] for c in d["countries"].values() if c.get("a2")}, d["types"])
        except Exception: _DZ = ({}, [])
    return _DZ
DZK = {"Flood": "flood", "Extreme weather": "storm", "Earthquake": "quake", "Landslide": "landslide", "Wildfire": "wildfire", "Drought": "drought", "Extreme temperature": "temp", "Volcanic activity": "volcano"}
HZC_T = {"ko": ("이 나라에 기록된 재난 — 움직이는 화면", "2000~2025년 사망 {n}명", "출처: EM-DAT(CRED) · Our World in Data. 사망자가 기록된 재난 유형만, 많은 순서로 보여 줍니다.", "재난·분쟁 21가지 모두 보기 →"),
 "en": ("Disasters recorded in this country, in motion", "{n} deaths, 2000–2025", "Source: EM-DAT (CRED) via Our World in Data. Only disaster types with recorded deaths, largest first.", "See all 21 hazards →"),
 "es": ("Desastres registrados en este país, en movimiento", "{n} muertes, 2000–2025", "Fuente: EM-DAT (CRED) vía Our World in Data. Solo tipos con muertes registradas, de mayor a menor.", "Ver los 21 riesgos →"),
 "fr": ("Catastrophes enregistrées dans ce pays, en mouvement", "{n} décès, 2000–2025", "Source : EM-DAT (CRED) via Our World in Data. Seuls les types ayant causé des décès, du plus au moins grave.", "Voir les 21 risques →"),
 "ar": ("الكوارث المسجلة في هذا البلد، بالحركة", "{n} وفاة، 2000–2025", "المصدر: EM-DAT (CRED) عبر Our World in Data. أنواع الكوارث التي سُجلت فيها وفيات فقط، من الأكبر.", "عرض المخاطر الواحد والعشرين →"),
 "vi": ("Thiên tai đã ghi nhận ở quốc gia này, dạng chuyển động", "{n} người chết, 2000–2025", "Nguồn: EM-DAT (CRED) qua Our World in Data. Chỉ các loại có người chết được ghi nhận, từ nhiều đến ít.", "Xem cả 21 hiểm họa →"),
 "id": ("Bencana yang tercatat di negara ini, bergerak", "{n} kematian, 2000–2025", "Sumber: EM-DAT (CRED) melalui Our World in Data. Hanya jenis bencana dengan kematian tercatat, terbesar dulu.", "Lihat 21 bahaya →")}
def hz_clips(L, iso):
    by, types = dz(); v = by.get(iso)
    if not v: return ""
    rows = sorted(((n, DZK.get(t_)) for t_, n in zip(types, v) if n and DZK.get(t_)), reverse=True)[:4]
    if not rows: return ""
    h, cap, srcn, more = HZC_T.get(L) or HZC_T["en"]; lang = L if L in ("ko", "es", "fr", "ar", "vi", "id") else "en"
    loc = {"ko": "ko-KR", "en": "en-US", "es": "es-ES", "fr": "fr-FR", "ar": "ar", "vi": "vi-VN", "id": "id-ID"}.get(L, "en-US")
    items = json.dumps([[k, cap.replace("{n}", f"{n:,}" if L in ("ko", "en") else f"{n:,}".replace(",", " " if L == "fr" else "."))] for n, k in rows], ensure_ascii=False)
    return sec("hzclips", h, f'''<div class="hzcl" data-l="{lang}" data-it=\'{e(items)}\'></div><p class="note">{e(srcn)} <a href="/hazards/{"" if L == "ko" else "?l=" + lang}">{e(more)}</a></p>
<style>.hzcl{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}}</style>
<script src="/hazards/hzfx.js" defer></script><script src="/hazards/hzfx2.js" defer></script><script src="/hazards/hzstory.js" defer></script>
<script>addEventListener("DOMContentLoaded",function(){{var X=window.HZFX;document.querySelectorAll(".hzcl").forEach(function(w){{if(!X)return;var N=X.NM[w.dataset.l]||X.NM.en;w.innerHTML=JSON.parse(w.dataset.it).map(function(a){{return X.card(a[0],"none",N[a[0]],"",a[1]).replace("<figure ","<figure data-hzk='"+a[0]+"' data-hzl='"+w.dataset.l+"' ")}}).join("")}})}})</script>''')

def sec(id_, h, body):
    return f'<section class="sec" id="{id_}"><h2>{e(h)}</h2>{body}</section>' if body else ""

GL = {"ko": ("{c} 한눈에 보기", "사진", "핵심 자료", "주요 뉴스·공식 자료", "정부 과제", "예산 사업", "유망 사업", "공개 입찰", "위험 단계", "원문 보기", "자료 기준", "참고 사진"),
 "en": ("{c} at a glance", "Photo", "Key data", "News and official sources", "Government priorities", "Funded projects", "Business opportunities", "Open tenders", "Risk level", "Read source", "Data as of", "Reference photo"),
 "es": ("{c} de un vistazo", "Foto", "Datos clave", "Noticias y fuentes oficiales", "Prioridades del gobierno", "Proyectos con presupuesto", "Oportunidades de negocio", "Licitaciones abiertas", "Nivel de riesgo", "Ver fuente", "Datos al", "Foto de referencia"),
 "fr": ("{c} en un coup d'œil", "Photo", "Données clés", "Actualités et sources officielles", "Priorités du gouvernement", "Projets financés", "Opportunités d'affaires", "Appels d'offres ouverts", "Niveau de risque", "Voir la source", "Données au", "Photo de référence"),
 "ar": ("{c} في لمحة", "صورة", "بيانات أساسية", "أخبار ومصادر رسمية", "أولويات الحكومة", "مشاريع ممولة", "فرص أعمال", "مناقصات مفتوحة", "مستوى المخاطر", "اقرأ المصدر", "البيانات حتى", "صورة مرجعية"),
 "vi": ("{c} trong nháy mắt", "Ảnh", "Dữ liệu chính", "Tin tức và nguồn chính thức", "Ưu tiên của chính phủ", "Dự án có ngân sách", "Cơ hội kinh doanh", "Gói thầu đang mở", "Mức rủi ro", "Xem nguồn", "Dữ liệu đến", "Ảnh tham khảo"),
 "id": ("{c} sekilas", "Foto", "Data utama", "Berita dan sumber resmi", "Prioritas pemerintah", "Proyek berdana", "Peluang bisnis", "Tender terbuka", "Tingkat risiko", "Baca sumber", "Data per", "Foto referensi")}
def glance(iso, L, d, name):
    g = GL.get(L) or GL["en"]; t = T[L]
    ph = PHOTOS.get(iso)
    lv = lvl(iso)
    nums = [(len(G(d, "agenda", L) or []), g[4]), (len(G(d, "projects", L) or []), g[5]), (len(G(d, "biz", L) or []), g[6]), (len(d.get("tenders") or []), g[7])]
    pic = (f'<figure class="gl-ph"><img src="{e(ph["src"])}" referrerpolicy="no-referrer" alt="{e(g[11])}: {e(ph.get("place",""))}" loading="lazy" width="1600" height="900">'
           f'<figcaption>{e(g[11])}: {e(ph.get("place",""))} · <a href="{e(ph["page"])}" target="_blank" rel="noopener nofollow">{e(ph["artist"])}</a> · {e(ph["license"])} · Wikimedia Commons</figcaption></figure>') if ph else ""
    data = (f'<div class="gl-data"><p class="gl-k">{e(g[2])}</p><div class="gl-n">' + "".join(f'<div><b>{n or "—"}</b><span>{e(lb)}</span></div>' for n, lb in nums) + '</div>'
            + (f'<p class="gl-r"><span>{e(g[8])}</span> <span class="lvl" data-l="{lv}">{e(t["rl"][lv])}</span></p>' if lv else "")
            + f'<p class="gl-a">{e(g[10])} {e(d.get("updated") or "—")}</p></div>')
    srcs = [x for x in (d.get("sources") or []) if isinstance(x, dict) and str(x.get("url", "")).startswith("http")][:4]
    def card(x):
        tt = x.get("title") or ""
        if L != "ko" and re.search("[가-힣]", tt): tt = STE.T.get(tt) or re.sub(r"^https?://(www\.)?([^/]+).*$", r"\2", x["url"])
        m = re.split(r"\s[–—-]\s", tt, maxsplit=1)
        pub, head_ = (m[0], m[1]) if len(m) == 2 else (re.sub(r"^https?://(www\.)?([^/]+).*$", r"\2", x["url"]), tt)
        return f'<a class="gl-nw" href="{e(x["url"])}" target="_blank" rel="noopener nofollow"><i>{e(pub[:1].upper())}</i><span><small>{e(pub)}</small><b>{e(head_)}</b><em>{e(g[9])} ↗</em></span></a>'
    news = (f'<div class="gl-news"><p class="gl-k">{e(g[3])}</p>' + "".join(card(x) for x in srcs) + '</div>') if srcs else ""
    return f'<section class="glance"><h2>{e(g[0].format(c=name))}</h2><div class="gl-top">{pic}{data}</div>{news}</section>'

# USGS place names for countries whose English name differs (used as a regex on the page)
QALIAS = {"TR": "Turkey|Türkiye", "RU": "Russia", "IR": "Iran", "US": "Alaska|California|Hawaii|Nevada|Oregon|Washington|Idaho|Montana|Utah|Texas|Oklahoma|Puerto Rico|U\\.S\\. Virgin Islands",
          "CD": "Democratic Republic of the Congo|DR Congo", "KR": "South Korea", "KP": "North Korea", "TW": "Taiwan", "VN": "Vietnam", "LA": "Laos",
          "BO": "Bolivia", "VE": "Venezuela", "SY": "Syria", "MM": "Myanmar", "PG": "Papua New Guinea", "FM": "Micronesia", "TZ": "Tanzania", "GB": "United Kingdom|UK"}
def country_page(iso, L):
    t, d, c = T[L], DATA.get(iso) or {}, BY[iso]
    name = nm(iso, L)
    path = url(L, iso); alts = {l: url(l, iso) for l in LANGS}
    title = t["title_cty"].format(c=name)
    summ = G(d, "summary", L) or ""
    desc = (summ[:150] + "…") if len(summ) > 150 else (summ or t["desc_cty"].format(c=name))
    r = risk_txt(d, L); lv = lvl(iso)
    body = []
    _dir_start = len(body)  # 공식 사이트·언론·환경 디렉터리: 분석 본문 뒤(출처 앞)로 옮김
    if not c.get("reg"):
        _texts = {
            "ko": ("정부사업 핵심 사이트", "공식 기관 확인", "정부 기관 여부 검증 대기", "공식 기관 링크", "확인된 사이트"),
            "en": ("Government business sites", "Official source verified", "Agency verification pending", "official source links", "verified sites"),
            "es": ("Portales públicos de negocios", "Fuente oficial verificada", "Verificación pendiente", "enlaces oficiales", "sitios verificados"),
            "fr": ("Portails publics d'affaires", "Source officielle vérifiée", "Vérification en attente", "liens officiels", "sites vérifiés"),
            "ar": ("مواقع الأعمال الحكومية", "مصدر رسمي موثق", "بانتظار التحقق", "روابط رسمية", "مواقع موثقة"),
            "vi": ("Cổng kinh doanh chính phủ", "Đã xác minh chính thức", "Đang chờ xác minh", "liên kết chính thức", "đã xác minh"),
            "id": ("Portal bisnis pemerintah", "Sumber resmi terverifikasi", "Verifikasi lembaga tertunda", "tautan resmi", "situs terverifikasi")
        }
        _title, _verified, _pending, _unit, _countlab = _texts.get(L, _texts["en"])
        _list = GOV_BUSINESS_SITES.get(iso, [])
        _number = GOV_SITE_COVERAGE["country_counts"][iso]["verified"]
        _note = (f"최소 3개 공식 사이트 목표 · 현재 {_number}/3개 검증 · 미검증 후보는 공식 기관으로 인정하지 않습니다." if L == "ko"
                 else f"Target: at least 3 official sites · {_number}/3 verified. Unverified directory candidates are not confirmed official agencies.")
        _cards = []
        for _site in _list:
            _ok = _site["verification"] == "official_primary"
            _category = {"procurement": ("입찰·조달", "Procurement"), "support": ("기업·지원", "Business support"),
                         "investment": ("투자진흥", "Investment")}.get(_site["category"], ("공공사업", "Public business"))
            _name = _site["name_ko"] if L == "ko" else _site["name_en"]
            _status = _verified if _ok else _pending
            _caption = _category[0] if L == "ko" else _category[1]
            _cards.append(f'<a class="card" href="{e(_site["url"])}" target="_blank" rel="noopener noreferrer nofollow"'
                          f' style="display:block;text-decoration:none"><b>{e(_name)}</b>'
                          f'<p class="note">{e(_caption)} · {e(_status)}</p>'
                          f'<small>{e(_site["url"])}</small></a>')
        _empty = ("아직 검증된 공식 사이트가 없습니다. 검수 후 등록합니다." if L == "ko"
                  else "No verified official sites yet. This country remains in the review queue.")
        _html = (f'<p class="note">{e(_note)}</p><div class="cards">{"".join(_cards)}</div>'
                 if _cards else f'<p class="note">{e(_note)} {e(_empty)}</p>')
        body.append(sec("government-business-sites", _title, _html))
        # News is not an official government tender source. It links to the
        # original newsroom and does not copy/reproduce article contents.
        _news = COUNTRY_NEWS_SITES[iso]
        _news_n = COUNTRY_NEWS_COVERAGE["country_counts"][iso]["publisher_links_recorded"]
        _news_title = "국가별 언론·뉴스 원문" if L == "ko" else "Original national news publishers"
        _news_note = (f"서로 다른 언론사 최소 3곳 목표 · 현재 {_news_n}/3곳 등록. 국가기관 발표, 공영방송, 민영 언론을 구분합니다. 기사 정확성·편집 독립성·실시간 수집은 별도 검증합니다."
                      if L == "ko" else f"Target: 3 distinct national news publishers · {_news_n}/3 recorded. Public, state-affiliated and private outlets are labelled separately. This is not live news or editorial validation.")
        _news_cards = []
        for _publisher in _news:
            _publisher_label = _publisher["name_ko"] if L == "ko" else _publisher["name_en"]
            _publisher_type = _publisher["publisher_type"].replace("_"," ")
            _news_cards.append(
                f'<a class="card" href="{e(_publisher["url"])}" target="_blank" rel="noopener noreferrer nofollow" style="display:block;text-decoration:none">'
                f'<b>{e(_publisher_label)}</b><p class="note">{e(_publisher_type)} · {e("발행사 원문" if L == "ko" else "Original publisher website")}</p>'
                f'<small>{e(_publisher["url"])}</small></a>')
        _news_html = f'<p class="note">{e(_news_note)}</p><div class="cards">{"".join(_news_cards)}</div>'
        body.append(sec("country-news-sources", _news_title, _news_html))
        # Public, ungated and explicit about source confidence. A worldwide
        # directory fallback is never presented as a country's own agency.
        _ewe_t = {
            "ko": ("환경 · 날씨 · 비상사태 공식기관", ("환경·기후", "기상·날씨", "재난·비상사태"),
                   "국가기관 링크 후보 · 접속/실시간 경보 미검증", "국가기관 미연결 · 국제기구 디렉터리에서 검색",
                   "지역 경보/대피는 현지 정부 공식 발표와 긴급전화로 확인하세요. 이 링크는 실시간 비상 알림이 아닙니다."),
            "en": ("Environment, weather & emergency authorities", ("Environment", "Meteorology", "Disaster & emergency"),
                   "National agency candidate · live/alert status unverified", "No national agency linked · search global official directory",
                   "Follow local government emergency orders and emergency numbers. These links are not a real-time warning system."),
            "es": ("Medio ambiente, meteorología y emergencias", ("Medio ambiente", "Meteorología", "Emergencias"),
                   "Organismo nacional candidato · no verificado en vivo", "Sin enlace nacional · buscar en directorio internacional",
                   "Siga las alertas y órdenes oficiales locales. Estos enlaces no son alertas en tiempo real."),
            "fr": ("Environnement, météo et urgences", ("Environnement", "Météo", "Urgences"),
                   "Organisme national candidat · non vérifié en direct", "Aucun lien national · chercher dans l'annuaire international",
                   "Suivez les consignes officielles locales. Ces liens ne sont pas des alertes en temps réel."),
            "ar": ("البيئة والطقس والطوارئ", ("البيئة", "الأرصاد", "الطوارئ"),
                   "رابط جهة وطنية مرشح · غير متحقق منه مباشرة", "لا يوجد رابط وطني · ابحث في الدليل الدولي",
                   "اتبع تعليمات الطوارئ المحلية الرسمية. هذه ليست إنذارات مباشرة."),
            "vi": ("Môi trường, thời tiết và khẩn cấp", ("Môi trường", "Khí tượng", "Khẩn cấp"),
                   "Liên kết cơ quan quốc gia đề xuất · chưa xác thực trực tiếp", "Chưa có liên kết quốc gia · tra cứu danh bạ quốc tế",
                   "Tuân thủ cảnh báo và hướng dẫn khẩn cấp của chính quyền địa phương."),
            "id": ("Lingkungan, cuaca dan kedaruratan", ("Lingkungan", "Meteorologi", "Darurat"),
                   "Calon tautan lembaga nasional · belum diverifikasi langsung", "Belum ada tautan nasional · cari melalui direktori internasional",
                   "Ikuti instruksi darurat resmi pemerintah setempat, bukan hanya halaman ini.")
        }
        _head, _labs, _good, _missing, _warning = _ewe_t.get(L, _ewe_t["en"])
        _source = EWE_SITES[iso]
        _cards = []
        for _i, _kind in enumerate(("environment", "weather", "emergency")):
            _site = _source[_kind]
            _lab = _labs[_i]
            if _site is not None:
                _href = _site["url"]
                _nm = _site["name"]
                _state = _good
            else:
                _href = EWE_COVERAGE["international_directory_refs"][_kind]
                _nm = {"environment": "UNEP Environment Directory",
                       "weather": "WMO National Weather Services",
                       "emergency": "UNDRR National Disaster Authorities"}[_kind]
                _state = _missing
            _cards.append(f'<a class="card" href="{e(_href)}" target="_blank" rel="noopener noreferrer nofollow"'
                          f' style="display:block;text-decoration:none"><b>{e(_lab)}</b>'
                          f'<p>{e(_nm)}</p><p class="note">{e(_state)}</p></a>')
        _ewe_html = '<p class="note">' + e(_warning) + '</p><div class="cards">' + ''.join(_cards) + '</div>'
        body.append(sec("environment-weather-emergency", _head, _ewe_html))
    _dir_secs = body[_dir_start:]; del body[_dir_start:]
    if iso in GUIDES:
        body.append(f'<p class="regbar"><a class="chip" href="{url(L,iso)}guide/">{"How to sell to this government →" if L!="ko" else "이 나라 정부에 파는 법 →"}</a> <a class="chip" href="/{L}/mdb/">{"Development bank tenders" if L!="ko" else "개발은행·국제기구 조달"}</a></p>')
    if c.get("reg"):
        P = BY[c["parent"]]
        body.append(f'<p class="regbar"><span>{e(tx(L,"rg_parent"))}</span> <a class="chip" href="{url(L,P["iso"])}">{flag(P["iso"])} {e(nm(P["iso"],L))}</a></p>')
    elif regs_of(iso):
        body.append(f'<p class="regbar"><span>{e(tx(L,"rg_h"))}</span> ' + " ".join(f'<a class="chip" href="{url(L,x["iso"])}">{e(nm(x["iso"],L))}</a>' for x in regs_of(iso)) + '</p>')
    if not done(iso):
        body.append(f'<p class="summary">{e(tx(L,"rg_wait") if c.get("reg") else t["notyet"])}</p>')
    else:
        body.append(f'<p class="summary">{e(summ)}</p>')
        body.append(glance(iso, L, d, name))
        body.append(P3.cty_econ(iso, L))
        body.append(P3.cty_sanctions(iso, L))
        body.append(P3.next_box(iso, L, C3(), d))
        body.append(P3.cty_intel(iso, L))
        st = G(d, "status", L)
        if st:
            rs = tx(L, "rs")
            body.append(sec("status", tx(L, "rg_stat"), "".join(f'<div class="kv"><span>{e(rs[k])}</span><span>{e(" · ".join(st[k]) if isinstance(st[k], list) else st[k])}</span></div>' for k in rs if st.get(k))))
        body.append(sec("leader", t["leader"], f"<p>{e(G(d,'leader',L))}</p>" if G(d,'leader',L) else ""))
        body.append(sec("agenda", t["agenda"], mlock(L, iso, "agenda", [f"<li>{e(x)}</li>" for x in (G(d, "agenda", L) or []) if x], n=3)))
        def pj(p):
            p = p if isinstance(p, dict) else {"title": p}
            kv = "".join(f'<div class="kv"><span>{e(t[k])}</span><span>{e(p.get(k))}</span></div>' for k in ("ministry", "budget", "status") if p.get(k))
            link = f'<a href="{e(p["url"])}" rel="nofollow noopener" target="_blank">{e(t["sources"])}</a>' if str(p.get("url","")).startswith("https://") else ""
            return f'<details class="folder"><summary><b>{e(p.get("title"))}</b>{f"<span class=bd>{e(p.get(chr(98)+chr(117)+chr(100)+chr(103)+chr(101)+chr(116)))}</span>" if p.get("budget") else ""}</summary><div class="fb">{f"<p>{e(p.get(chr(100)+chr(101)+chr(116)+chr(97)+chr(105)+chr(108)))}</p>" if p.get("detail") else ""}{kv}{link}</div></details>'
        pjs = G(d, "projects", L) or []
        body.append(sec("projects", t["projects"], mlock(L, iso, "projects", [pj(p) for p in pjs], ("", ""))))
        bzs = G(d, "biz", L) or [{"title": x} for x in (d.get("items") or [])]
        pi = pub_idx(len(bzs))
        def bz(b, i):
            b = b if isinstance(b, dict) else {"title": b}
            if i == pi:
                return f'<div class="card"><p class="note">{"이번 주 공개" if L=="ko" else "Open this week"}</p><h3>{e(b.get("title"))}</h3>{f"<p>{e(b.get(chr(119)+chr(104)+chr(121)))}</p>" if b.get("why") else ""}{f"<p class=note>{e(b.get(chr(116)+chr(97)+chr(114)+chr(103)+chr(101)+chr(116)))}</p>" if b.get("target") else ""}</div>'
            return f'<a class="card locked" data-mi="{i}" data-iso="{iso}" href="{P3.paylink(L, "biz", iso)}"><h3>{e(b.get("title"))}</h3><p class="note">🔒 {ux("lockcard", L)}</p></a>'
        body.append(sec("biz", t["biz"], (f'<div class="cards">{"".join(bz(b, i) for i, b in enumerate(bzs))}</div>' + (lockbox(L, iso, len(bzs) - 1) if len(bzs) > 1 else "")) if bzs else ""))
        def td(x):
            _dl = str(x.get("deadline") or ""); _past = bool(re.match(r"\d{4}-\d{2}-\d{2}$", _dl)) and _dl < TODAY; _new = P3._is_new(x, TODAY) and not _past
            _hot = (not _past) and bool(re.match(r"\d{4}-\d{2}-\d{2}$", _dl)) and (datetime.date.fromisoformat(_dl) - datetime.date.fromisoformat(TODAY)).days <= 15
            _mk = ("📁 " + P3.pt("closed", L) + " · ") if _past else ""
            return f'<li class="{"tpast" if _past else ("thot" if _hot else "")}{" tnew" if _new else ""}">{_mk}<b>{e(x.get("title"))}</b>{P3.NB(L) if _new else ""}<span class="note"> · {e(x.get("buyer",""))}{" · "+e(t["deadline"])+" "+e(x.get("deadline")) if x.get("deadline") else ""}</span> <button class="btn xs member" data-act="watch" data-iso="{iso}" data-title="{e(x.get("title"))}" data-deadline="{e(x.get("deadline",""))}">{e(t["watch"])}</button></li>'
        tds = sorted([x for x in (G(d, "tenders", L) or []) if x], key=_open_first)
        body.append(sec("tenders", t["tenders"], mlock(L, iso, "tenders", [td(x) for x in tds])))
        def oda(x): return f'<li><b>{e(x.get("title"))}</b><span class="note"> · {e(" · ".join(str(v) for v in [x.get("program"), x.get("stage"), x.get("amount")] if v))}</span></li>'
        body.append(sec("oda", t["oda"], mlock(L, iso, "oda", [oda(x) for x in (G(d, "oda", L) or []) if x])))
        def kw(x): return f'<li><b>{e(x.get("company"))}</b> — {e(x.get("title"))} <span class="note">{e(" · ".join(str(v) for v in [x.get("year"), x.get("value")] if v))}</span></li>'
        _kw = mlock(L, iso, "krwins", [kw(x) for x in (G(d, "krwins", L) or []) if x]); body.append(sec("krwins", t["krwins"], f'<div class="sgate">{_kw}</div>' if _kw else ""))
        def ks(x): return f'<li><b>{e(x.get("title"))}</b><span class="note"> · {e(x.get("org",""))}</span>{" — "+e(x.get("detail")) if x.get("detail") else ""}</li>'
        body.append(sec("krsupport", t["krsupport"], mlock(L, iso, "krsupport", [ks(x) for x in (G(d, "krsupport", L) or []) if x])))
        g = G(d, "gov", L) or {}
        gn = mlock(L, iso, "gov", [f"<li>{e(x)}</li>" for x in (g.get("notices") or []) if x])
        gl = f'<p><a href="{e((d.get("gov") or {}).get("url"))}" target="_blank" rel="noopener nofollow">{e(g.get("title") or (d.get("gov") or {}).get("title"))}</a></p>' if str((d.get("gov") or {}).get("url", "")).startswith("https://") else ""
        body.append(sec("gov", t["gov"], gl + gn))
    _cy = cyber_country(L, iso)
    if _cy: body.append(sec("cyber", (CYB_T.get(L) or CYB_T["en"])[3], _cy))
    # risk/econ/sanctions always (risk exists for all)
    if r:
        cols = "".join(f'<div><b>{lab}</b><p>{e(" · ".join(r.get(k) or []) or "—")}</p></div>' for k, lab in (("disaster", "🌪"), ("conflict", "⚔"), ("epidemic", "🦠")))
        body.append(sec("risk", t["risk"], f'<p>{f"<span class=lvl data-l={lv}>{e(t[chr(114)+chr(108)][lv])}</span>" if lv else ""} <span class="note">{e(r.get("checked",""))}</span></p><div class="risk">{cols}</div>'))
    _hc = hz_clips(L, iso)
    if _hc: body.append(_hc)
    ag = CT["agencies"]["country"].get(iso)
    if ag: body.append(sec("agencies", tx(L, "ag"), "<ul>" + "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a></li>' for n, u in ag) + "</ul>"))
    body.append(f'<section class="sec" id="localhaz" data-iso="{iso}" data-en="{e(QALIAS.get(iso) or re.escape(nm(iso, "en")))}" hidden><h2>{e(tx(L,"n_eh"))}</h2><ul></ul></section>')
    ec = G(d, "econ", L)
    if ec: body.append(sec("econ", t["econ"], f'<p>{e(ec.get("rating","—"))} · K-SURE {e(ec.get("ksure","—"))} · {e((ec.get("fx") or {}).get("code",""))} {e((ec.get("fx") or {}).get("change_30d",""))}</p>'))
    sc = G(d, "sanctions", L)
    if sc: body.append(sec("sanctions", t["sanctions"], f'<p>{e(", ".join(sc.get("programs") or []) or "—")}</p><p class="note">{e(sc.get("summary",""))}</p>'))
    body.extend(_dir_secs)
    body.append(sec("industry-discovery", "산업별 정보원" if L == "ko" else "Industry information sources", _industry_render(INDUSTRY_ROUTES, iso, L)))
    body.append(sec("enterprise-support", "기업·창업 지원기관" if L == "ko" else "Enterprise support institutions", _render_enterprise_support(ENTERPRISE_SUPPORT,iso,L)))
    body.append(sec("diplomatic-network", "외교·경제통상 정보" if L == "ko" else "Diplomatic and trade information", _render_diplomatic_network(DIPLOMATIC_NETWORK,iso,L)))
    # Public official-source candidate links, explicitly NOT live-verified.
    _official_section = _render_territory_defence(iso, bool(c.get("reg")), L, TERRITORY_SOURCE_SITES, NATIONAL_DEFENCE_SITES)
    if _official_section: body.append(sec("official-source-directory", "공식기관 정보원" if L == "ko" else "Official-source directory", _official_section))
    src = lst(d.get("sources"), lambda s: f'<li><a href="{e(s.get("url"))}" target="_blank" rel="noopener nofollow">{e(_stl(s.get("title"), s.get("url"), L))}</a></li>' if str(s.get("url","")).startswith("https://") else "")
    body.append(sec("sources", t["sources"], src))
    # sidebar
    same = [x for x in META if x["r"] == c["r"] and x["iso"] != iso and done(x["iso"])][:12]
    if c.get("reg"): same = [BY[x["iso"]] for x in REGS if x["iso"] != iso][:12]
    side = f"""<aside class="side">
<div class="box"><b>{ux("briefh", L)}</b><p class="note">{ux("briefn", L)}</p><a class="btn pri" href="/{L}/pricing/?p=brief&c={e(name)}#order">{ux("briefb", L)}</a></div>
<div class="box"><b>{e(t['alert_cta'])}</b><button class="btn member" data-act="follow" data-iso="{iso}">{e(t['cta_join'])}</button></div>
<div class="box"><b>{e(t['more_cty'])}</b><div class="mini">{''.join(f'<a href="{url(L,x["iso"])}">{flag(x["iso"])} {e(nm(x["iso"],L))}</a>' for x in same)}</div></div>

</aside>"""
    jl = ld({"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "inLanguage": L,
             "dateModified": d.get("updated") or TODAY, "about": ({"@type": "AdministrativeArea", "name": c["en"], "containedInPlace": {"@type": "Country", "name": BY[c["parent"]]["en"]}} if c.get("reg") else {"@type": "Country", "name": c["en"]}),
             "publisher": ORG, "mainEntityOfPage": BASE + path, "image": BASE + "/assets/og.jpg"})
    crumbs = ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "GOV RADAR", "item": BASE + f"/{L}/"},
        {"@type": "ListItem", "position": 2, "name": name, "item": BASE + path}]})
    ph = PHOTOS.get(iso); phs = f' style="--ph:url(/assets/c-{iso.lower()}.webp)"' if ph else ""
    phc = (f'<p class="phc">{e(PHC.get(L, PHC["en"]))}: {e(ph.get("place",""))} · <a href="{e(ph["page"])}" target="_blank" rel="noopener nofollow">{e(ph["artist"])}</a> · {e(ph["license"])} · Wikimedia Commons</p>') if ph else ""
    hero = f"""<section class="chero"><div class="in">
<p class="crumb"><a href="/{L}/">GOV RADAR</a> / {e(t['regions'][c['r']])}{(' / <a href="'+url(L,c['parent'])+'">'+e(nm(c['parent'],L))+'</a> / '+e(tx(L,'rgt')[c['type']])) if c.get('reg') else ''}</p>
<div class="ct">{flag(iso, 'big')}<div><h1>{e(name)}</h1><p class="alt">{(e(c['en']) + ' · ') if L not in ('en','ko') else (e(c['en']) + ' · ' if L=='ko' else '')}{iso}{' · Commonwealth' if c.get('cw') else ''}</p></div></div>
<p class="meta">{e(t['updated'])} {e(d.get('updated','—'))}{(' · '+e(t['asof'])+' '+e(_asof(d, L))) if _asof(d, L) else ''}{f" · <span class=lvl data-l={lv}>{e(t['rl'][lv])}</span>" if lv else ''}</p>
</div></section>"""
    if iso in NEWS_SUPPLEMENT:
        _supp_labels = {"ko": ("보완 뉴스·공식 발표 출처", "국내 독립 언론사 수에 포함하지 않는 참고 출처입니다. 실시간 수집·기사 사실성은 미검증입니다."),
                        "en": ("Supplemental news and official references", "Not counted as domestic independent publishers. Live collection and article accuracy are unverified."),
                        "es": ("Fuentes complementarias", "Referencias adicionales, no verificadas en tiempo real."),
                        "fr": ("Sources complémentaires", "Références supplémentaires, non vérifiées en direct."),
                        "ar": ("مصادر تكميلية", "مراجع إضافية غير متحقق منها مباشرة."),
                        "vi": ("Nguồn bổ sung", "Nguồn tham khảo bổ sung, chưa xác minh trực tiếp."),
                        "id": ("Sumber tambahan", "Referensi tambahan, belum diverifikasi secara langsung.")}
        _st, _sn = _supp_labels.get(L, _supp_labels["en"])
        _scards = "".join(f'<a class="card" href="{e(r["url"])}" target="_blank" rel="noopener noreferrer nofollow"><b>{e(r["name"])}</b><p class="note">{e(r["scope"].replace("_"," "))}</p></a>' for r in NEWS_SUPPLEMENT[iso])
        body.append(sec("supplemental-news-sources", _st, f'<p class="note">{e(_sn)}</p><div class="cards">{_scards}</div>'))
    return head(L, title, desc, path, alts, jl + crumbs) + hero + f'<div class="in cgrid"><article>{"".join(body)}</article>{side}</div>' + foot(L)

_PHF = os.path.join(SRC, "photos.json")
PHOTOS = json.load(open(_PHF, encoding="utf8")) if os.path.exists(_PHF) else {}
for _k, _v in PHOTOS.items():
    _v["src"] = f"/assets/c-{_k.lower()}.webp" if os.path.exists(os.path.join(ROOT, "web", f"c-{_k.lower()}.webp")) else (_v.get("thumb") or "").replace("/1600px-", "/1280px-")
PHC = {"ko": "사진", "en": "Photo", "es": "Foto", "fr": "Photo", "ar": "صورة", "vi": "Ảnh", "id": "Foto"}
STK = json.load(open(os.path.join(SRC, "stock.json"), encoding="utf8"))
GUIDES = json.load(open(os.path.join(SRC, "guides.json"), encoding="utf8"))
# Country-specific primary government-business portals. Registry URLs are
# explicitly unverified candidates; never imply HTTP 200 == official agency.
from government_business_sites import load_directory as _load_gov_sites
GOV_BUSINESS_SITES, GOV_SITE_COVERAGE = _load_gov_sites(ROOT)
# Independent news-publisher navigation, never mixed into official tenders.
from country_news_sources import load_directory as _load_country_news
COUNTRY_NEWS_SITES, COUNTRY_NEWS_COVERAGE = _load_country_news(ROOT)
from news_supplemental_sources import load as _load_news_supplement
NEWS_SUPPLEMENT = _load_news_supplement(ROOT)
# Independent, curated candidate source directories (never live alert feeds).
from territory_defence_sections import load as _load_territory_defence, render as _render_territory_defence
TERRITORY_SOURCE_SITES, NATIONAL_DEFENCE_SITES = _load_territory_defence(ROOT)
# Distinct public country agencies: climate/environment, national weather and
# emergency/disaster office. Candidate links are NOT real-time integrations.
from environment_weather_emergency_sites import load_catalog as _load_ewe_catalog
EWE_SITES, EWE_COVERAGE = _load_ewe_catalog(ROOT)
from wmm_industry_routes import make as _industry_make, render as _industry_render, classify_tenders as _industry_tenders
INDUSTRY_ROUTES = _industry_make(ROOT)
from wmm_enterprise_support import make as _make_enterprise_support, render as _render_enterprise_support
ENTERPRISE_SUPPORT = _make_enterprise_support(ROOT)
from wmm_diplomatic_network import make as _make_diplomatic_network, render as _render_diplomatic_network
DIPLOMATIC_NETWORK = _make_diplomatic_network(ROOT)
for _iso, _d in DATA.items():
    if isinstance(_d.get("guide"), dict): GUIDES[_iso] = _d["guide"]
MDBI = [("WB","World Bank","세계은행","https://projects.worldbank.org/en/projects-operations/procurement",["world bank","세계은행","ibrd"]),
 ("ADB","Asian Development Bank","아시아개발은행","https://www.adb.org/projects/tenders",["adb","asian development bank","아시아개발은행"]),
 ("AfDB","African Development Bank","아프리카개발은행","https://www.afdb.org/en/projects-and-operations/procurement",["afdb","african development bank","아프리카개발은행"]),
 ("IDB","Inter-American Development Bank","미주개발은행","https://www.iadb.org/en/how-we-can-work-together/procurement/procurement-projects/procurement-notices",["inter-american","미주개발은행"]),
 ("EBRD","EBRD","유럽부흥개발은행","https://ecepp.ebrd.com",["ebrd","유럽부흥개발은행"]),
 ("AIIB","AIIB","아시아인프라투자은행","https://www.aiib.org/en/opportunities/business/project-procurement/index.html",["aiib","아시아인프라투자은행"]),
 ("UNGM","UN Global Marketplace","UN 조달 (UNGM)","https://www.ungm.org",["ungm","undp","unicef","unops","유엔","unido"]),
 ("KR","Korea EDCF · KOICA","한국 EDCF·KOICA","",["edcf","koica","수출입은행","대외경제협력기금","코이카"])]
ORGL = {"WB": ("wb.svg", "https://www.worldbank.org", "World Bank Group", "세계은행그룹"),
 "ADB": ("adb.svg", "https://www.adb.org", "Asian Development Bank", "아시아개발은행"),
 "AfDB": ("afdb.svg", "https://www.afdb.org", "African Development Bank", "아프리카개발은행"),
 "IDB": ("idb.svg", "https://www.iadb.org", "Inter-American Development Bank", "미주개발은행"),
 "EBRD": ("ebrd.png", "https://www.ebrd.com", "EBRD", "유럽부흥개발은행"),
 "AIIB": ("aiib.svg", "https://www.aiib.org", "AIIB", "아시아인프라투자은행"),
 "UNGM": ("un.svg", "https://www.un.org", "United Nations", "유엔(UN)"),
 "KR": ("koica.png", "https://www.koica.go.kr", "KOICA", "한국국제협력단(KOICA)")}
_HAN = re.compile(r"[가-힣]")
def _lv(xe, x, keys, en):
    for k in keys:
        v = (xe.get(k) if en else None) or x.get(k)
        if v and (not en or not _HAN.search(str(v))): return v
    return ""
def _evo(x, L):
    org, city = x.get("org", ""), x.get("city", "")
    if L != "ko":
        org = x.get("org_en") or ("Local host" if org == "현지 주최" else org)
        city = x.get("city_en") or city
        org, city = ("" if _HAN.search(str(org)) else org), ("" if _HAN.search(str(city)) else city)
    return " · ".join(v for v in (org, city) if v)
def mdb_items():
    out = []
    for iso, d in DATA.items():
        en = d.get("en") or {}
        for kind, arr, arr_en in (("oda", d.get("oda") or [], en.get("oda") or []), ("tenders", d.get("tenders") or [], en.get("tenders") or [])):
            for i, x in enumerate(arr):
                if not isinstance(x, dict): continue
                txt = json.dumps(x, ensure_ascii=False).lower().replace("남아프리카개발은행", "dbsa")
                m = next((b for b in MDBI if any(k in txt for k in b[4])), None)
                if m: out.append({"iso": iso, "b": m, "kind": kind, "x": x, "xe": arr_en[i] if i < len(arr_en) and isinstance(arr_en[i], dict) else {}})
    return out
def guide_page(iso, L):
    g = GUIDES[iso]; en = L != "ko"; c = BY[iso]; name = nm(iso, L)
    v = lambda k: ((g.get("en") or {}).get(k) or g.get(k)) if en else g.get(k)
    title = (f"How to sell to the Government of {c['en']}" if en else f"{name} 정부에 파는 법 — 조달 포털·등록·현지 요건")
    li = lambda a: "<ul>" + "".join(f"<li>{e(x)}</li>" for x in (a or [])) + "</ul>"
    body = f"""<section class="chero"><div class="in"><p class="crumb"><a href="/{L}/">GOV RADAR</a> / <a href="{url(L,iso)}">{e(name)}</a></p><div class="ct">{flag(iso,'big')}<div><h1>{e(title)}</h1><p class="alt">{"Checked" if en else "확인일"} {e(g.get('checked',''))}</p></div></div></div></section>
<div class="in stock"><blockquote class="summary">{e(v('who') or '')}</blockquote>
<h2>{"Procurement portals" if en else "조달 포털"}</h2><ul>{''.join(f'<li><a href="{e(p["url"])}" target="_blank" rel="noopener nofollow">{e((p.get("name_en") if en else None) or p["name"])}</a>{"" if en else " — "+e(p.get("note",""))}</li>' for p in g.get('portals',[]))}</ul>
<div class="sgate"><h2>{"How to take part" if en else "참여 순서"}</h2><ol>{''.join(f"<li>{e(x)}</li>" for x in (v('steps') or []))}</ol>
<h2>{"Local preference & limits" if en else "현지 우대·제한"}</h2>{li(v('local'))}
<p><b>{"Bid language" if en else "입찰 언어"}</b> · {e(v('lang') or '—')}</p>
{f'<h2>{"Development-bank projects" if en else "개발은행 사업"}</h2><p>{e(v("mdb"))}</p>' if v('mdb') else ''}
{f'<h2>{"Good to know" if en else "알아 둘 점"}</h2>'+li(v('tips')) if v('tips') else ''}</div>
<h2>{"Sources" if en else "자료 원문"}</h2><ul class="src">{''.join(f'<li><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["title"])}</a></li>' for x in g.get('sources',[]))}</ul>
<p class="note">{"Summary of public sources. Check the original and latest rules before bidding." if en else "공개 자료 요약입니다. 입찰 전 원문과 최신 규정을 확인하세요."}</p>
<p><a class="btn pri" href="{url(L,iso)}">{e(name)} {"radar" if en else "레이더 보기"}</a> <a class="btn" href="/{L}/mdb/">{"Development bank tenders" if en else "개발은행·국제기구 조달"}</a></p></div>"""
    jl = ld({"@context": "https://schema.org", "@type": "HowTo", "name": title, "inLanguage": L, "step": [{"@type": "HowToStep", "text": x} for x in (v('steps') or [])]})
    return head(L, title + " · GOV RADAR", (v('who') or '')[:150], f"{url(L,iso)}guide/", {l: f"{url(l,iso)}guide/" for l in LANGS}, jl) + body + foot(L)
def mdb_page(L):
    en = L != "ko"; items = mdb_items()
    t_ = "Tenders & deadlines — governments and development banks" if en else "입찰·마감 보드 — 각국 정부와 개발은행"
    inst = "".join(f'<a class="orgp" href="{e(b[3])}" target="_blank" rel="noopener"><span class="ot"><img src="/assets/org-{ORGL[b[0]][0]}" alt="{e(b[1])} logo" loading="lazy"></span><span class="on"><b>{e(b[1] if en else b[2])}</b><small>{e(b[3].split("/")[2])}</small><em>{"Open procurement portal ↗" if en else "조달 포털 열기 ↗"}</em></span></a>' for b in MDBI if b[3])
    wall = "".join(f'<a class="orgw" href="{e(ORGL[k][1])}" target="_blank" rel="noopener" title="{e(ORGL[k][2] if en else ORGL[k][3])}"><img src="/assets/org-{ORGL[k][0]}" alt="{e(ORGL[k][2])} logo" loading="lazy"><span>{e(ORGL[k][2] if en else ORGL[k][3])}</span></a>' for k in ORGL)
    credit = ("Logos: Wikimedia Commons (public domain; KOICA logo CC BY-SA 3.0). Each logo is the trademark of its institution and is shown only to identify it; it does not imply any partnership with GOV RADAR." if en else "로고 출처: 위키미디어 공용(퍼블릭 도메인, KOICA 로고는 CC BY-SA 3.0). 각 로고는 해당 기관의 상표이며 기관을 알아보기 쉽게 하려고 표시합니다. GOV RADAR와의 제휴를 뜻하지 않습니다.")
    rows = "".join(f'<div class="card"><p class="note"><a href="{url(L,x["iso"])}">{flag(x["iso"])} {e(nm(x["iso"],L))}</a> · {e(x["b"][1] if en else x["b"][2])}</p><h3>{e((x["xe"].get("title") if en else None) or x["x"].get("title",""))}</h3><p class="note">{e(" · ".join(str(v) for v in [_lv(x["xe"], x["x"], ("buyer", "agency"), en), _lv(x["xe"], x["x"], ("value", "amount"), en), x["x"].get("deadline")] if v))}</p>{f"<a href={chr(34)}{e(x[chr(120)][chr(117)+chr(114)+chr(108)])}{chr(34)} target=_blank rel=noopener>{chr(8599)}</a>" if str(x["x"].get("url","")).startswith("https://") else ""}</div>' for x in items)
    body = f"""<section class="chero"><div class="in"><p class="crumb"><a href="/{L}/">GOV RADAR</a></p><h1>{e(t_)}</h1></div></section>
<div class="in stock"><h2 id="deadlines">{e(P3.TENDER_DISCLOSURE.get(L, P3.TENDER_DISCLOSURE["en"])["heading"])}</h2><p class="note">{e(P3.TENDER_DISCLOSURE.get(L, P3.TENDER_DISCLOSURE["en"])["warning"])} <a href="{P3.paylink(L, "fit")}">{"Partnership consultation (free) →" if en else "프로젝트 파트너십 무료 상담 →"}</a> · <a href="/{L}/pricing/?p=fit#order">{"Fit review (by quote) →" if en else "공고 1건 적합도 검토 (상담 후 견적) →"}</a></p>{P3.deadline_board(L, C3())}
<h2 id="past">{P3.pt("h_mdb", L)}</h2>{P3.past_board(L, C3())}
<h2>{"Development banks and UN agencies" if en else "개발은행·국제기구"}</h2><p class="summary">{"Lender-financed projects follow the lender's procurement rules and are more open to foreign firms. Start by registering on each institution's portal." if en else "차관 사업은 해당 기관의 조달 규정을 따라 외국 기업에 상대적으로 열려 있습니다. 기관별 포털 등록부터 시작하세요."}</p><div class="orgwall">{wall}</div>
<h2>{"Institution portals" if en else "기관별 조달 포털"}</h2><div class="orgps">{inst}</div><p class="note orgc">{e(credit)}</p>
<h2>{"Projects in the radar" if en else "레이더에 잡힌 사업"} ({len(items)})</h2><div class="cards">{rows or '<p class="note">—</p>'}</div></div>"""
    return head(L, t_ + " · GOV RADAR", t_, f"/{L}/mdb/", {l: f"/{l}/mdb/" for l in LANGS}) + body + foot(L)

CONF = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "conflict.json"), encoding="utf-8"))
ME = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "mideast.json"), encoding="utf-8"))
VPOL = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "verify.json"), encoding="utf-8"))
VBC = {"ok":"#067647;background:#ecfdf3;border-color:#75e0a7","mid":"#b54708;background:#fffaeb;border-color:#fec84b","low":"#475467;background:#f9fafb;border-color:#d0d5dd","bad":"#b42318;background:#fef3f2;border-color:#fda29b"}
def vbh(v, en):
    x = VPOL["verdicts"].get(v, VPOL["verdicts"]["unv"])
    return f'<span class="vb" style="color:{VBC[x["c"]]}" title="{e(x["d_en"] if en else x["d_ko"])}">{e(x["en"] if en else x["ko"])}</span>'
def policy_html(en):
    r = VPOL["rules_en" if en else "rules_ko"]
    return (f'<h2 id="v-rules" data-toc="{"Rules" if en else "검증 원칙"}">{"Verification policy" if en else "GOV RADAR 검증 원칙"}</h2><ol>' + "".join(f"<li>{e(x)}</li>" for x in r) + "</ol>"
            + f'<ul class="src" id="v-tiers" data-toc="{"Source tiers" if en else "출처 등급"}">' + "".join(f'<li><b>T{x["n"]}</b> {e(x["en"] if en else x["ko"])}</li>' for x in VPOL["tiers"]) + "</ul>"
            + f'<p class="vleg" id="v-verdicts" data-toc="{"Verdict labels" if en else "판정 표시"}">' + "".join(f'{vbh(k,en)} {e(VPOL["verdicts"][k]["d_en"] if en else VPOL["verdicts"][k]["d_ko"])}<br>' for k in VPOL["verdicts"] if k != "unv") + "</p>")
VCSS = "<style>.vb{display:inline-block;font-size:11px;font-weight:700;padding:1px 6px;border-radius:4px;margin-right:6px;border:1px solid;white-space:nowrap}.cfh{border-left:4px solid #b42318}.sref a{font-size:11px;margin-left:3px}.vleg{line-height:2;font-size:13px}</style>"
GEO = {"iran": dict(focus="IR,OM,AE,SA,QA,KW,IQ,BH", hl="IR", pts=[[26.57, 56.25]]),
       "ukraine": dict(focus="UA,BY,MD,RO", hl="UA", pts=[[48.0, 37.8]]),
       "korea": dict(focus="KR,KP,JP", hl="KP", pts=[[38.3, 127.0], [39.0, 125.75]]),
       "taiwan": dict(focus="TW,PH,JP", hl="TW", pts=[[24.5, 119.6]]),
       "lebanon": dict(focus="LB,IL,SY,JO,CY", hl="LB", pts=[[33.1, 35.5]])}
WORLDPTS = [[26.57, 56.25], [48.0, 37.8], [38.3, 127.0], [24.5, 119.6], [33.1, 35.5]]
SCEN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "scenarios.json"), encoding="utf-8"))
def hotmap(focus, hl="", pts=(), cls=""):
    return f"""<div class="hotmap {cls}" data-focus="{e(focus)}" data-hl="{e(hl)}" data-pts='{json.dumps(list(pts))}' role="img" aria-label="radar map"></div>"""
def scen_html(L):
    en = L != "ko"
    cards = "".join(f'<div class="card"><h3>{flag(x["iso"]) if x["iso"]!="UN" else "🌐"} {e(x["en"] if en else x["ko"])}</h3><p>{e(x["s_en"] if en else x["s_ko"])}</p><ul>' + "".join(f"<li>{e(i)}</li>" for i in (x["prep_en"] if en else x["prep_ko"])) + f'</ul><p class="now">{vbh(x["v"], en)}<b>{"Latest indicator" if en else "현재 실제 지표"} ({e(x.get("date") or SCEN.get("updated", ""))}{"" if en else " 기준"})</b> ·{e(x["now_en"] if en else x["now_ko"])}</p></div>' for x in SCEN["items"])
    return f'<h2 id="scenarios">{"Preparedness scenarios (hypothetical)" if en else "국가별 대비 시나리오 (가정)"}</h2><div class="callout">{e(SCEN["note_en"] if en else SCEN["note_ko"])}</div><div class="scen">{cards}</div>'
def liveboard(L, mode="full"):
    names = {iso: [nm(iso, L), BY[iso]["slug"]] for iso in BY if not BY[iso].get("reg")}
    names.setdefault("TW", [{"ko": "대만", "es": "Taiwán", "fr": "Taïwan", "ar": "تايوان", "vi": "Đài Loan", "id": "Taiwan"}.get(L, "Taiwan"), ""])
    hd = {"ko": ("지금 세계 상황 — 전쟁·분쟁·자연재해·감염병, 확인된 사실만", "공식 기관 자료는 정기적으로 수집하지만 기관별 성공 시각은 다릅니다 · 상황 해설은 근거 검증 후 별도 갱신합니다 · 화면 시각은 모든 자료의 실시간 검증을 보장하지 않습니다 · 최신 경보는 공식기관 원문을 확인하세요"),
          "en": ("World situation now — wars, conflicts, natural disasters & outbreaks, verified facts only", "Official agency feeds are collected on schedules, with different last-success times · Editorial summaries update only after source review · A displayed timestamp is not proof that every item is current · Check official agencies for active warnings"), **UX["lbh"]}.get(L) or ("World situation now — wars, conflicts, natural disasters & outbreaks, verified facts only", "Official agency feeds are collected on schedules, with different last-success times · Editorial summaries update only after source review · A displayed timestamp is not proof that every item is current · Check official agencies for active warnings")
    return (f'<div class="liveboard" data-mode="{mode}" data-names=\'{e(json.dumps(names, ensure_ascii=False))}\'>'
            f'<h2>{e(hd[0])}</h2><p class="note">{e(hd[1])} · <a href="/{L}/conflict/#official">{ux("lbo", L)}</a></p><div class="lb-body"><p class="note">…</p></div></div>')
LVN = {"war": ("큰 전쟁", "Major wars", "올해·작년 교전 사망 1만 명 이상"), "minor": ("작은 전쟁", "Minor wars", "1천~9,999명"),
       "conflict": ("무력분쟁", "Armed conflicts", "100~999명"), "skirmish": ("국지 충돌", "Skirmishes and clashes", "100명 미만")}
def allconf_html(L):
    en = L != "ko"; C = CONF; S = C["sources"]; A = C.get("all_conflicts"); U = C.get("unrest")
    if not A: return ""
    lk = lambda i: f'<a href="{e(S[i]["u"])}" target="_blank" rel="noopener">[{i+1}]</a>'
    rows = ""
    for lv, (k, en_, dn) in LVN.items():
        its = [x for x in A["items"] if x["level"] == lv]
        if not its: continue
        rows += f'<tr class="acg"><th colspan="4">{e(en_ if en else k)} · {len(its)}{"" if en else "건"} <small>({e(dn) if not en else {"war":"10,000+ combat deaths in current or previous year","minor":"1,000–9,999","conflict":"100–999","skirmish":"under 100"}[lv]})</small></th></tr>'
        rows += "".join(f'<tr><td><span class="acf">{"".join(flag(i) for i in x["iso"][:5])}</span>{e(x["en"] if en else x["ko"])}</td><td>{e(x["start"])}</td><td>{e(x["d25"])}</td><td><b>{e(x["d26"])}</b></td></tr>' for x in its)
    n = len(A["items"])
    h = (f'<h2 id="all-conflicts">{"All ongoing armed conflicts" if en else "지금 진행 중인 무력분쟁 전체"} ({n})</h2>'
         f'<p class="note">{e(A["note_en"] if en else A["note_ko"])} {"As of" if en else "기준"} {e(A["asof"])} · {"Source" if en else "출처"} {lk(A["src"])}</p>'
         f'<div class="actw"><table class="act"><thead><tr><th>{"Conflict" if en else "분쟁"}</th><th>{"Since" if en else "시작"}</th><th>{"Deaths 2025" if en else "2025년 사망"}</th><th>{"Deaths 2026" if en else "2026년 사망"}</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if U:
        cards = "".join(f'<div class="card urc"><h3>{flag(x["iso"])} {e(x["en"] if en else x["ko"])}</h3><p class="note">{e(x["when_en"] if en else x["when_ko"])}</p><p>{e(x["text_en"] if en else x["text_ko"])} <span class="sref">{"".join(lk(i) for i in x["src"])}</span></p></div>' for x in U["items"])
        h += (f'<h2 id="unrest">{"Riots and mass unrest" if en else "폭동·대규모 시위"} ({len(U["items"])})</h2>'
              f'<p class="note">{e(U["note_en"] if en else U["note_ko"])}</p><div class="cards urs">{cards}</div>')
    return h
def conflict_page(L):
    en = L != "ko"; C = CONF; S = C["sources"]
    sr = lambda a: '<span class="sref">' + "".join(f'<a href="{e(S[i]["u"])}" target="_blank" rel="noopener">[{i+1}]</a>' for i in (a or []) if i < len(S)) + "</span>"
    t_ = "War, conflict, natural disaster & outbreak watch — verified facts only" if en else "전쟁·분쟁·자연재해·감염병 상황판 — 확인된 사실만"
    LV = {"war": "WAR" if en else "전쟁", "tension": "TENSION" if en else "긴장", "watch": "WATCH" if en else "경계"}
    def gm(h):
        g = GEO.get(h["id"]) or dict(focus=h["iso"], hl=h["iso"], pts=[])
        return hotmap(g["focus"], g["hl"], g["pts"])
    cards = "".join(f'<div class="card"><div class="cf-h2"><div><h3>{flag(h["iso"])} {e(h["en"] if en else h["ko"])} <span class="lv {h["level"]}">{LV.get(h["level"],"")}</span></h3><p class="note">{e(h["status_en"] if en else h["status_ko"])}</p></div>{gm(h)}</div><ul>' + "".join(f'<li>{vbh(f["v"],en)}{e(f["en"] if en else f["ko"])}{sr(f.get("src"))}</li>' for f in h["facts"] if f["v"] != "unv") + f'</ul><p class="note">{e(h["biz_en"] if en else h["biz_ko"])}</p></div>' for h in C["hotspots"])
    prep = "".join(f'<li>{vbh(p["v"],en)}{e(p["en"] if en else p["ko"])}{sr(p.get("src"))}' + (f'<br><small class="note">{e(p.get("note_en") if en else p.get("note_ko"))}</small>' if (p.get("note_en") if en else p.get("note_ko")) else "") + "</li>" for p in C["prep"] if p["v"] != "unv")
    claims = "".join(f'<li>{vbh(p["v"],en)}“{e(p["en"] if en else p["ko"])}”<br><small class="note">{e(p["note_en"] if en else p["note_ko"])}</small></li>' for p in C["claims"])
    srcs = "".join(f'<li><a href="{e(z["u"])}" target="_blank" rel="noopener">{e(_stl(z["t"], z["u"], L))}</a> <small class="note">T{z["tier"]}</small></li>' for z in S)
    body = f"""<section class="chero img-cf"><div class="in cfhero"><div><p class="crumb"><a href="/{L}/">GOV RADAR</a></p><h1>{e(t_)}</h1><p class="lede">{"Wars and conflicts (US DoD, JCS, CENTCOM, NATO, EU), earthquakes, tsunamis, typhoons, floods, wildfires, volcanoes, outbreaks and near-Earth asteroids (USGS, GDACS, WHO, NASA) — cross-checked with wire services and specialist press." if en else "전쟁·분쟁(미 국방부·합참·CENTCOM·NATO·EU)과 지진·쓰나미·태풍·홍수·산불·화산·감염병·소행성(USGS·GDACS·WHO·NASA) 발표를 통신사·전문매체와 교차 확인합니다."}</p></div>{hotmap("WORLD", "IR,UA,KP,TW,LB", WORLDPTS)}</div></section>
<div class="in stock">{liveboard(L)}<p class="cta">{hz_link(L)}</p><h2 style="margin-top:40px">{"Detail with sources" if en else "출처가 달린 상세 내용"}</h2><blockquote class="summary cfh"><b>{"As of" if en else "기준일"} {e(C["updated"])}</b> · {e(C["summary_en"] if en else C["summary_ko"])}<br><small class="note">{e(C["advice_en"] if en else C["advice_ko"])}</small></blockquote>
<div class="cards c2">{cards}</div>
{allconf_html(L)}
{scen_html(L)}
<h2>{"National preparedness policies — fact-checked" if en else "각국 대비 정책 — 사실 확인"}</h2><ul>{prep}</ul>
<h2>{"Circulating claims — verdicts" if en else "떠도는 주장 판정"}</h2><ul>{claims}</ul>
<div class="card" style="border-left:4px solid #b54708"><p class="note">{"WEEKLY · ANALYSIS MEMBERS" if en else "주간 · 분석 회원"}</p><h3>{"Hormuz & Middle East risk brief" if en else "호르무즈·중동 리스크 브리프"}</h3><p><b>{e(ME["week"])}</b> — {e(ME["headline_en"] if en else ME["headline_ko"])}</p><p class="note">{"Full indicators (oil, transit, insurance), item-by-item verdicts and the weekly action checklist are for analysis members." if en else "유가·통항·보험 지표, 항목별 검증 판정, 이번 주 할 일 체크리스트 전체는 분석 회원에게 제공합니다."}</p><p><a class="btn pri" href="{P3.paylink(L, "risk")}">{"Analysis member · US$20/mo →" if en else "분석 회원 월 20,000원으로 보기 →"}</a></p></div>
<p><a class="btn" href="/{L}/ready/">{"Preparedness centre →" if en else "재난 대비센터 →"}</a> <a class="btn" href="/{L}/prepare/">{"Home stockpile kit →" if en else "가정 비축 키트 →"}</a> <a class="btn" href="/{L}/verify/">{"Verification policy" if en else "검증 원칙"}</a></p>
<h2>{"Sources" if en else "출처"}</h2><ol class="src">{srcs}</ol></div>"""
    jl = ld({"@context": "https://schema.org", "@type": "WebPage", "name": t_, "inLanguage": L, "dateModified": C["updated"], "publisher": ORG})
    return head(L, t_ + " · GOV RADAR", (C["summary_en"] if en else C["summary_ko"])[:155], f"/{L}/conflict/", {l: f"/{l}/conflict/" for l in LANGS}, jl + VCSS + JSVM + '<script src="/assets/hotmap.js" defer></script>') + body + f'<section class="band" id="alerts"><div class="in">{AB.strip("ko" if L=="ko" else "en")}</div></section>' + foot(L)
def verify_page(L):
    en = L != "ko"; t_ = "How GOV RADAR verifies information" if en else "GOV RADAR는 정보를 이렇게 검증합니다"
    body = f"""<section class="chero"><div class="in"><p class="crumb"><a href="/{L}/">GOV RADAR</a></p><h1>{e(t_)}</h1></div></section>
<div class="in stock"><p class="summary">{"Every country, region, tender and conflict item is cross-checked daily. Each item carries a verdict and its sources; unverified items are not published." if en else "국가·지역·입찰·분쟁 정보는 매일 교차검증합니다. 항목마다 판정과 출처를 함께 싣고, 확인되지 않은 내용은 공개하지 않습니다."}</p>{policy_html(en)}
<p><a class="btn" href="/{L}/conflict/">{"Conflict watch" if en else "전쟁·분쟁 상황판"}</a></p></div>"""
    return head(L, t_ + " · GOV RADAR", t_, f"/{L}/verify/", {l: f"/{l}/verify/" for l in LANGS}, VCSS) + body + foot(L)
import gen_build_section as GB
import pages2 as P2
import pages3 as P3
ABOUT_TOC = {'ko': ('구축 현황', '구축된 기능', '로드맵', '회사 정보'), 'en': ('Status', 'What is built', 'Roadmap', 'Company'), 'es': ('Estado', 'Funciones', 'Hoja de ruta', 'Empresa'), 'fr': ('État', 'Fonctions', 'Feuille de route', 'Société'), 'ar': ('الحالة', 'ما تم بناؤه', 'خارطة الطريق', 'الشركة'), 'vi': ('Hiện trạng', 'Đã xây dựng', 'Lộ trình', 'Công ty'), 'id': ('Status', 'Yang sudah dibangun', 'Peta jalan', 'Perusahaan')}
def about_page(L):
    lk = "ko" if L == "ko" else "en"; a = GB.A[lk]
    sec_ = GB.section(lk).replace(GB.BASE + f"/{lk}/", f"/{L}/").replace('<h2 class="grb-h">', '<h1 class="grb-h">', 1).replace('</h2><p class="grb-p">', '</h1><p class="grb-p">', 1)
    jl = ld({"@context": "https://schema.org", "@type": "AboutPage", "name": a["h"], "inLanguage": L, "publisher": ORG, "description": a["lede"]})
    tl = ABOUT_TOC.get(L) or ABOUT_TOC["en"]
    sec_ = sec_.replace('<div class="grb-top">', f'<div class="grb-top" id="about-top" data-toc="{tl[0]}">', 1).replace('<div class="grb-mods">', f'<div class="grb-mods" id="about-built" data-toc="{tl[1]}">', 1).replace('<div class="grb-road">', f'<div class="grb-road" id="about-road" data-toc="{tl[2]}">', 1)
    return head(L, a["h"] + " · GOV RADAR", a["lede"][:150], f"/{L}/about/", {l: f"/{l}/about/" for l in LANGS}, jl + GB.CSS) + sec_ + foot(L)

RB = {"ko": ("재난 대비센터", "지금 위험할 때 할 일, 우리 집 30·60·90일·1년 준비 계획, 물·식량·전원 계산기, 가족 대피·연락카드를 한 곳에서. 공식기관 지침 기반이며 무료입니다.", "재난 대비센터 열기"),
      "en": ("Preparedness centre", "What to do when danger strikes, a 30/60/90-day and 1-year home plan, water, food and power calculators, and a family contact card — free and based on official guidance.", "Open the preparedness centre"),
      "es": ("Centro de preparación", "Qué hacer ante un peligro, un plan para el hogar de 30/60/90 días y 1 año, calculadoras de agua, comida y energía, y una tarjeta de contacto familiar — gratis y basado en guías oficiales.", "Abrir el centro de preparación"),
      "fr": ("Centre de préparation", "Que faire face au danger, un plan pour le foyer à 30/60/90 jours et 1 an, des calculateurs d'eau, de nourriture et d'énergie, et une carte de contact familiale — gratuit et fondé sur les consignes officielles.", "Ouvrir le centre de préparation"),
      "ar": ("مركز الاستعداد", "ما تفعله عند الخطر، وخطة منزلية لـ30/60/90 يومًا وعام كامل، وحاسبات للماء والطعام والطاقة، وبطاقة اتصال عائلية — مجانًا وبناءً على الإرشادات الرسمية.", "افتح مركز الاستعداد"),
      "vi": ("Trung tâm phòng bị", "Việc cần làm khi gặp nguy hiểm, kế hoạch gia đình 30/60/90 ngày và 1 năm, công cụ tính nước, thức ăn và điện, thẻ liên lạc gia đình — miễn phí, dựa trên hướng dẫn chính thức.", "Mở trung tâm phòng bị"),
      "id": ("Pusat kesiapsiagaan", "Yang dilakukan saat bahaya, rencana rumah tangga 30/60/90 hari dan 1 tahun, kalkulator air, makanan, dan listrik, serta kartu kontak keluarga — gratis dan berdasarkan panduan resmi.", "Buka pusat kesiapsiagaan")}
HZL_T = {"ko": "재난·분쟁 17가지 세계 지도로 보기", "en": "17 hazards on the world map", "es": "17 riesgos en el mapa mundial", "fr": "17 risques sur la carte du monde", "ar": "17 خطرًا على خريطة العالم", "vi": "17 loại hiểm họa trên bản đồ thế giới", "id": "17 bahaya di peta dunia"}
def hz_link(L, cls="btn"):
    return f'<a class="{cls}" href="/hazards/{"" if L == "ko" else "?l=en"}">{e(HZL_T.get(L) or HZL_T["en"])} →</a>'

HZB_T = {"ko": ("재난·분쟁·사이버 공격 21가지를 움직이는 화면으로", "홍수·지진·산불, 폭염·한파·장기 정전·물 오염부터 전쟁·시위·감염병, 사이버 공격까지. 나라를 누르면 그 나라에 기록된 재난·분쟁만 모아 보여 줍니다."),
 "en": ("Twenty-one hazards, in motion", "From floods, quakes, wildfires, heatwaves, cold waves and long power cuts, water contamination to war, protest, epidemics and cyberattacks. Tap a country to see only what has been recorded there."),
 "es": ("Veintiún riesgos, en movimiento", "De inundaciones, terremotos e incendios a guerras, protestas epidemias y ciberataques. Toque un país para ver solo lo registrado allí."),
 "fr": ("Vingt et un risques, en mouvement", "Inondations, séismes et feux de forêt, mais aussi guerres, manifestations épidémies et cyberattaques. Touchez un pays pour voir ce qui y a été enregistré."),
 "ar": ("واحد وعشرون خطرًا في حركة", "من الفيضانات والزلازل والحرائق إلى الحروب والاحتجاجات والأوبئة والهجمات السيبرانية. اضغط على دولة لترى ما سُجّل فيها فقط."),
 "vi": ("Hai mươi mốt loại hiểm họa chuyển động", "Từ lũ lụt, động đất, cháy rừng đến chiến tranh, biểu tình dịch bệnh và tấn công mạng. Chạm vào một quốc gia để xem những gì đã ghi nhận ở đó."),
 "id": ("Dua puluh satu bahaya yang bergerak", "Dari banjir, gempa dan kebakaran hutan hingga perang, unjuk rasa wabah, serta serangan siber. Ketuk sebuah negara untuk melihat yang tercatat di sana.")}
HZP = {"ko": ("재생", "일시정지", "이 재난 세계 지도에서 보기"), "en": ("Play", "Pause", "See this on the world map"), "es": ("Reproducir", "Pausa", "Verlo en el mapa mundial"),
 "fr": ("Lecture", "Pause", "Voir sur la carte du monde"), "ar": ("تشغيل", "إيقاف مؤقت", "شاهده على خريطة العالم"), "vi": ("Phát", "Tạm dừng", "Xem trên bản đồ thế giới"), "id": ("Putar", "Jeda", "Lihat di peta dunia")}
STB = {"ko": "이 재난 이야기·설명 보기", "en": "Story and explainer", "es": "Historia y explicación", "fr": "Récit et explications", "ar": "القصة والشرح", "vi": "Câu chuyện và giải thích", "id": "Cerita dan penjelasan"}
def hz_band(L):
    h, p_ = HZB_T.get(L) or HZB_T["en"]
    pl, pa, mp = HZP.get(L) or HZP["en"]
    lang = L if L in ("ko", "es", "fr", "ar", "vi", "id") else "en"
    href = f'/hazards/{"" if L == "ko" else "?l=en"}'
    return f'''<section class="band hzst" id="hz16"><div class="in"><h2>{e(h)}</h2><p class="note" style="font-size:15px;max-width:46em">{e(p_)}</p>
<div class="hzs" id="hzs" data-l="{lang}"><div class="hzs-stage" id="hzss"></div><div class="hzs-bar"><button type="button" class="hzs-pp" id="hzspp" aria-label="{e(pa)}" data-pl="{e(pl)}" data-pa="{e(pa)}">❚❚</button><b class="hzs-nm" id="hzsnm"></b><span class="hzs-pr" id="hzspr"></span><button type="button" class="hzs-st" id="hzsst">{e(STB.get(L) or STB["en"])}</button><a class="hzs-go" href="{href}">{e(mp)} →</a></div>
<div class="hzs-th" id="hzsth" role="tablist"></div></div><p class="cta">{hz_link(L)}</p></div></section>
<style>.hzst .hzs{{margin-top:26px}}.hzs-stage{{position:relative;aspect-ratio:16/7;border-radius:14px;overflow:hidden;background:#05090f}}.hzs-stage .hzc{{position:absolute;inset:0;margin:0;opacity:0;visibility:hidden;transition:opacity .6s}}.hzs-stage .hzc.on{{opacity:1;visibility:visible}}.hzs-stage .hzc-v{{height:100%;aspect-ratio:auto!important;border-radius:0}}.hzs-stage .hzc-tag{{font-size:clamp(20px,3vw,40px)!important;padding:10px 18px!important}}
.hzs-bar{{display:flex;align-items:center;gap:14px;margin:12px 0 18px;flex-wrap:wrap}}.hzs-st{{border:0;background:#0b1220;color:#fff;border-radius:999px;padding:9px 16px;font:inherit;font-weight:700;font-size:14px;cursor:pointer}}.hzs-stage .hzc{{cursor:pointer}}.hzs-pp{{width:40px;height:40px;border-radius:50%;border:1px solid var(--line,#ccd);background:none;color:inherit;font:inherit;font-size:13px;cursor:pointer}}.hzs-nm{{font-size:20px}}.hzs-pr{{flex:1;min-width:120px;height:3px;background:rgba(127,127,127,.25);position:relative;border-radius:2px;overflow:hidden}}.hzs-pr i{{position:absolute;left:0;top:0;bottom:0;background:currentColor;width:0}}.hzs-go{{font-size:15px}}
.hzs-th{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}.hzs-th button{{all:unset;cursor:pointer;display:block;border-radius:10px;overflow:hidden;outline:2px solid transparent;outline-offset:2px;transition:outline-color .2s,transform .2s}}.hzs-th button:hover{{transform:translateY(-2px)}}.hzs-th button[aria-selected=true]{{outline-color:#3b82f6}}.hzs-th .hzc{{margin:0}}.hzs-th .hzc-tag{{font-size:13px!important}}
@media(max-width:760px){{.hzs-stage{{aspect-ratio:4/3}}.hzs-th{{grid-template-columns:repeat(3,1fr);gap:6px}}.hzs-th .hzc-tag{{font-size:11px!important;padding:3px 6px!important}}.hzs-nm{{font-size:17px}}.hzs-go{{flex-basis:100%}}}}</style>
<script src="/hazards/hzfx.js" defer></script><script src="/hazards/hzfx2.js" defer></script><script src="/hazards/hzstory.js" defer></script><script>addEventListener("DOMContentLoaded",function(){{var w=document.getElementById("hzs"),X=window.HZFX;if(!w||!X)return;var l=w.dataset.l,N=X.NM[l]||X.NM.en,G=X.G||X.K,st=document.getElementById("hzss"),th=document.getElementById("hzsth"),nm=document.getElementById("hzsnm"),pp=document.getElementById("hzspp"),pr=document.getElementById("hzspr");
st.innerHTML=G.map(function(k){{return X.card(k,"none",N[k],"","").replace("<figure ","<figure data-hzk='"+k+"' data-hzl='"+l+"' ")}}).join("");var sb=document.getElementById("hzsst");if(sb)sb.addEventListener("click",function(){{if(window.HZSTORY)HZSTORY.open(G[cur],l)}});th.innerHTML=G.map(function(k,i){{return'<button type="button" role="tab" data-i="'+i+'" aria-label="'+N[k]+'">'+X.card(k,"none",N[k],"","")+'</button>'}}).join("");pr.innerHTML="<i></i>";
var F=st.children,B=th.children,cur=-1,run=!matchMedia("(prefers-reduced-motion: reduce)").matches,t0=0,D=7000,bar=pr.firstChild;
function show(i){{if(cur>=0){{F[cur].classList.remove("on");B[cur].setAttribute("aria-selected","false")}}cur=(i+G.length)%G.length;F[cur].classList.add("on");B[cur].setAttribute("aria-selected","true");nm.textContent=N[G[cur]];t0=performance.now()}}
function tick(t){{if(run){{var f=(t-t0)/D;if(f>=1){{show(cur+1);f=0}}bar.style.width=(f*100)+"%"}}requestAnimationFrame(tick)}}
function setRun(r){{run=r;pp.textContent=r?"❚❚":"▶";pp.setAttribute("aria-label",r?pp.dataset.pa:pp.dataset.pl);if(r)t0=performance.now()-parseFloat(bar.style.width||0)/100*D}}
th.addEventListener("click",function(ev){{var b=ev.target.closest("button");if(!b)return;show(+b.dataset.i);bar.style.width="0"}});pp.addEventListener("click",function(){{setRun(!run)}});
show(0);setRun(run);requestAnimationFrame(tick)}});</script>'''

PZ = {"ko": [("사업과 입찰 기회를 찾습니다", "나라·산업 선택 → 진행 중 기회 → 참가 조건"), ("나와 가족의 위험에 대비합니다", "지역·재난 선택 → 지금 할 일과 준비 계획"), ("협력 참여 신청", "컨소시엄·협력 관심 등록 → 맞는 상대를 찾아 연락")],
 "en": [("Find business and tender opportunities", "Country and industry → open opportunities → entry conditions"), ("Prepare my family for risks", "Area and hazard → what to do now and a plan"), ("Apply to join a partnership", "Register interest in a consortium → we match and contact you")],
 "es": [("Buscar oportunidades de negocio y licitaciones", "País e industria → oportunidades abiertas → requisitos"), ("Preparar a mi familia ante riesgos", "Zona y riesgo → qué hacer ahora y un plan"), ("Solicitar unirse a una alianza", "Registre su interés en un consorcio → le buscamos socio y contactamos")],
 "fr": [("Trouver des affaires et des appels d'offres", "Pays et secteur → opportunités ouvertes → conditions"), ("Préparer ma famille aux risques", "Zone et risque → que faire maintenant et un plan"), ("Demander à rejoindre un partenariat", "Inscrivez votre intérêt pour un consortium → nous trouvons le partenaire et vous contactons")],
 "ar": [("ابحث عن فرص الأعمال والمناقصات", "الدولة والقطاع ← الفرص المفتوحة ← شروط المشاركة"), ("جهّز أسرتي لمواجهة المخاطر", "المنطقة والخطر ← ما تفعله الآن وخطة"), ("اطلب الانضمام إلى شراكة", "سجّل اهتمامك بتحالف ← نجد الشريك المناسب ونتواصل معك")],
 "vi": [("Tìm cơ hội kinh doanh và gói thầu", "Quốc gia, ngành → cơ hội đang mở → điều kiện tham gia"), ("Chuẩn bị cho gia đình trước rủi ro", "Khu vực, hiểm họa → việc cần làm ngay và kế hoạch"), ("Đăng ký tham gia hợp tác", "Đăng ký quan tâm liên danh → chúng tôi tìm đối tác và liên hệ")],
 "id": [("Cari peluang bisnis dan tender", "Negara dan industri → peluang terbuka → syarat ikut"), ("Siapkan keluarga menghadapi risiko", "Wilayah dan bahaya → yang dilakukan sekarang dan rencana"), ("Daftar ikut kemitraan", "Daftarkan minat konsorsium → kami carikan mitra dan menghubungi Anda")]}
HS = {"ko": ("나라·업종·키워드로 찾기", "예: 베트남, 태양광, 병원", "찾기", "업종으로 바로 보기"),
 "en": ("Search by country, industry or keyword", "e.g. Vietnam, solar, hospital", "Search", "Jump to an industry"),
 "es": ("Buscar por país, sector o palabra", "p. ej. Vietnam, solar, hospital", "Buscar", "Ir a un sector"),
 "fr": ("Chercher par pays, secteur ou mot-clé", "ex. Vietnam, solaire, hôpital", "Chercher", "Aller à un secteur"),
 "ar": ("ابحث بالدولة أو القطاع أو كلمة", "مثال: فيتنام، طاقة شمسية، مستشفى", "بحث", "انتقل إلى قطاع"),
 "vi": ("Tìm theo quốc gia, ngành hoặc từ khóa", "vd: Việt Nam, điện mặt trời, bệnh viện", "Tìm", "Xem theo ngành"),
 "id": ("Cari menurut negara, industri atau kata kunci", "mis. Vietnam, surya, rumah sakit", "Cari", "Langsung ke industri")}
GM = {"ko": ("193개국 전체 목록 펼치기", "목록 접기"), "en": ("Show all 193 countries", "Collapse list"), "es": ("Ver los 193 países", "Contraer"), "fr": ("Voir les 193 pays", "Réduire"),
 "ar": ("عرض الدول الـ193", "طي القائمة"), "vi": ("Xem đủ 193 quốc gia", "Thu gọn"), "id": ("Lihat semua 193 negara", "Ciutkan")}
def hsearch(L):
    a, ph, b, ind = HS.get(L) or HS["en"]
    chips = "".join(f'<a class="hs-c" href="/{L}/mdb/?s={k}#deadlines">{e(nk if L == "ko" else ne)}</a>' for k, nk, ne, *_ in P3.SECT)
    return f'''<form class="hs" role="search" onsubmit="return false"><label class="hs-l" for="hsq">{e(a)}</label><div class="hs-r"><input id="hsq" type="search" autocomplete="off" placeholder="{e(ph)}"><button type="submit" class="hs-b">{e(b)}</button></div><div class="hs-out" id="hsout" hidden></div></form>
<p class="hs-ind"><span>{e(ind)}</span>{chips}</p>'''
SB = {"ko": ("돈을 내기 전에, 받게 될 결과물을 먼저 보세요", "실제로 주문하면 이런 국가 진출 브리프를 업종에 맞춰 받습니다. 남아프리카 한 나라는 회원 전용 내용까지 모두 열어 두었습니다.", ["정부 핵심 과제와 예산이 붙은 사업", "유망 사업마다 이유와 대상 바이어", "출처와 기준일, 확인하지 못한 점"], "샘플 브리프 전체 보기", "분석 의뢰하기"),
 "en": ("See what you get before you pay", "Order a brief and you receive one like this, tailored to your industry. South Africa is fully open, member-only parts included.", ["Government priorities and funded projects", "Why each opportunity fits, and who buys", "Sources, dates and what could not be confirmed"], "Open the full sample brief", "Request an analysis"),
 "es": ("Vea lo que recibirá antes de pagar", "Al pedir un informe recibe uno como este, adaptado a su sector. Sudáfrica está abierta por completo, incluida la parte para miembros.", ["Prioridades del gobierno y proyectos con presupuesto", "Por qué encaja cada oportunidad y quién compra", "Fuentes, fechas y lo que no se pudo confirmar"], "Ver el informe de muestra", "Solicitar un análisis"),
 "fr": ("Voyez ce que vous recevrez avant de payer", "En commandant, vous recevez une note comme celle-ci, adaptée à votre secteur. L'Afrique du Sud est entièrement ouverte, partie membres comprise.", ["Priorités du gouvernement et projets financés", "Pourquoi chaque opportunité convient, et qui achète", "Sources, dates et points non confirmés"], "Voir la note exemple", "Demander une analyse"),
 "ar": ("اطّلع على ما ستحصل عليه قبل الدفع", "عند الطلب تحصل على موجز مثل هذا مُكيّف لقطاعك. جنوب أفريقيا مفتوحة بالكامل بما فيها الأجزاء الخاصة بالأعضاء.", ["أولويات الحكومة والمشاريع الممولة", "لماذا تناسبك كل فرصة ومن يشتري", "المصادر والتواريخ وما لم يتأكد"], "افتح الموجز النموذجي", "اطلب تحليلًا"),
 "vi": ("Xem trước kết quả bạn nhận được trước khi trả tiền", "Khi đặt hàng, bạn nhận bản tóm tắt như thế này, theo đúng ngành của bạn. Nam Phi được mở toàn bộ, kể cả phần dành cho hội viên.", ["Ưu tiên của chính phủ và dự án có ngân sách", "Vì sao từng cơ hội phù hợp và ai là người mua", "Nguồn, ngày và điều chưa xác nhận được"], "Xem bản mẫu đầy đủ", "Yêu cầu phân tích"),
 "id": ("Lihat dulu hasilnya sebelum membayar", "Saat memesan Anda menerima ringkasan seperti ini, disesuaikan dengan industri Anda. Afrika Selatan dibuka penuh, termasuk bagian anggota.", ["Prioritas pemerintah dan proyek berdana", "Mengapa tiap peluang cocok dan siapa pembelinya", "Sumber, tanggal dan hal yang belum terkonfirmasi"], "Buka contoh ringkasan", "Minta analisis")}
def sample_band(L):
    h, p_, pts, b1, b2 = SB.get(L) or SB["en"]
    im = "sample-ko.webp" if L == "ko" else "sample-en.webp"
    return f'''<section class="band sbnd"><div class="in sbnd-g"><div><h2>{e(h)}</h2><p class="sbnd-p">{e(p_)}</p><ul>{"".join(f"<li>{e(x)}</li>" for x in pts)}</ul><p class="cta"><a class="btn pri" href="/{L}/sample/">{e(b1)}</a> <a class="btn" href="/{L}/request/">{e(b2)}</a></p></div>
<a class="sbnd-img" href="/{L}/sample/"><img src="/assets/{im}" alt="{e(b1)}" width="1290" height="1530" loading="lazy"></a></div></section>'''

TK = {"ko": ("정기 갱신", "마감 입찰 · 공식 경보 (원문 확인)"), "en": ("PERIODIC", "Tender deadlines · official alerts (verify source)"), "es": ("PERIÓDICO", "Plazos de licitación y alertas · verificar fuente"),
 "fr": ("PÉRIODIQUE", "Échéances et alertes officielles · vérifier la source"), "ar": ("تحديث دوري", "مواعيد المناقصات والتنبيهات · تحقق من المصدر"), "vi": ("ĐỊNH KỲ", "Hạn thầu và cảnh báo chính thức · kiểm tra nguồn"),
 "id": ("BERKALA", "Tenggat tender dan peringatan · cek sumber")}
def ticker(L):
    a, b = TK.get(L) or TK["en"]
    return f'<section class="tick" aria-label="{e(b)}" data-l="{L}"><div class="tick-l"><i></i>{e(a)}<span>{e(b)}</span></div><div class="tick-w"><div class="tick-t" id="tickt"></div></div></section>'

def purpose3(L):
    xs = PZ.get(L) or PZ["en"]
    hrefs = [f"/{L}/win/", f"/{L}/ready/", f"/{L}/consortium/"]
    ic = ["📑", "🛡️", "🤝"]
    return '<div class="pz">' + "".join(f'<a class="pz-b" href="{h}"><b>{e(t)} →</b><span>{e(d)}</span></a>' for (t, d), h, i in zip(xs, hrefs, ic)) + "</div>"

def ready_band(L):
    import ready_art as ART
    h, p_, b = RB.get(L) or RB["en"]
    return f'''<section class="rd-band"><div class="in rd-band-g"><div><h2>{e(h)}</h2><p>{e(p_)}</p><p><a class="rd-btn" href="/{L}/ready/">{e(b)} →</a> {hz_link(L, "rd-btn light")}</p></div><a class="rd-band-a" href="/{L}/ready/" aria-label="{e(h)}">{ART.hero()}</a></div></section>'''

def ready_page(L):
    import pages_ready as PR
    ko = L == "ko"
    t_ = "재난 대비센터 — 우리 집·우리 단체 맞춤 준비" if ko else "Preparedness centre — plans for your household and organisation"
    d_ = ("공식기관 지침을 바탕으로 재난별 행동, 가족 맞춤 30·60·90일·1년 계획, 물·식량·전원 계산기, 재고 교체표, 대피·연락카드를 제공합니다." if ko
          else "Actions by hazard, 30/60/90-day and 1-year household plans, water, food and power calculators, stock sheet and contact card — based on official guidance.")
    return head(L, t_ + " · GOV RADAR", d_, f"/{L}/ready/", {l: f"/{l}/ready/" for l in LANGS}) + PR.body(L) + foot(L)

def stock_page(L):
    en = L != "ko"; k = (lambda x, a: x[a + "_en"] if en else x[a + "_ko"]); nmk = (lambda x: x["en"] if en else x["ko"])
    pri = {"must": "Essential", "rec": "Recommended", "if": "If applicable"} if en else {"must": "필수", "rec": "권장", "if": "해당 시 필수"}
    H = (dict(t="Home stockpile kit — what, how much, which products", d="A practical home stockpile list: 20 categories, quantities for 2 adults over 14 days, and the actual products to buy.", cat="Full list of essentials", q="Quantities — 2 adults · 14 days", pr="Actual products", prp="Compare prices and stock through the links. No retailer partnership.", sf="Safety first", src="Sources")
         if en else dict(t="가정 비축 키트 — 무엇을, 얼마나, 어떤 제품으로", d="생활필수품 20개 분류, 성인 2명·14일 비축 수량, 실제로 살 제품 구성까지 한 페이지에 정리했습니다.", cat="생활필수품 전체 리스트", q="비축 수량 — 성인 2명 · 14일", pr="실제 제품 구성", prp="가격과 재고는 링크에서 비교하세요. 특정 판매처와 제휴하지 않았습니다.", sf="꼭 지킬 것", src="자료 원문"))
    def qv(q):
        if q["mode"] == "pd": return f'{q["per"]*28:g}{q["unit_ko"]} {"+" if en else "이상"}'
        if q["mode"] == "scale": return f'{q["lo"]}~{q["hi"]}{" " if en else ""}{q["unit_en"] if en else q["unit_ko"]}'
        return (q["txt_en"] if en else q["txt_ko"]).replace("{d}", "14").replace("{p}", "2")
    CN = {c["id"]: nmk(c) for c in STK["cats"]}
    from urllib.parse import quote
    body = f"""<section class="chero"><div class="in"><p class="crumb"><a href="/{L}/">GOV RADAR</a></p><h1>{e(H['t'])}</h1></div></section>
<section class="band" id="wmm-kits"><div class="in">{P3.wmm_kits(L)}</div></section>
<div class="in stock">
<p class="cta"><a class="btn pri" href="/{L}/ready/">{"Open the preparedness centre — plan, calculators, contact card →" if en else "재난 대비센터 열기 — 맞춤 계획·계산기·연락카드 →"}</a></p><blockquote class="summary">{e(STK['giles']['en' if en else 'ko'])}<br><small class="note">{e(STK['giles']['note_en' if en else 'note_ko'])}</small></blockquote>
<div class="cards">{''.join(f'<div class="card"><h3>{e(nmk(x))}</h3><p>{e(k(x,"p"))}</p></div>' for x in STK['stages'])}</div>
<h2>{e(H['cat'])}</h2><div class="cards">{''.join(f'<div class="card"><h3>{e(nmk(c))} <span class="st-pri {c["pri"]}">{pri[c["pri"]]}</span></h3><p>{e(k(c,"items"))}</p></div>' for c in STK['cats'])}</div>
<h2>{e(H['q'])}</h2><table class="qt">{''.join(f'<tr><td>{e(nmk(q))}</td><td><b>{e(qv(q))}</b></td></tr>' for q in STK['qty'])}</table>
<h2>{e(H['pr'])}</h2><p class="note">{e(H['prp'])}</p><div class="cards">{''.join(f'<div class="card"><p class="note">{e(CN.get(x["cat"],""))}</p><h3>{e(nmk(x))}</h3><p>{e(k(x,"spec"))}</p><p><a href="https://search.shopping.naver.com/search/all?query={quote(x["q"])}" target="_blank" rel="noopener nofollow">{"Naver Shopping" if en else "네이버쇼핑"}</a> · <a href="https://www.coupang.com/np/search?q={quote(x["q"])}" target="_blank" rel="noopener nofollow">{"Coupang" if en else "쿠팡"}</a></p></div>' for x in STK['products'])}</div>
<h2>{e(H['sf'])}</h2><ul>{''.join(f'<li>{e(x)}</li>' for x in STK['safety_en' if en else 'safety_ko'])}</ul>
<h2>{e(H['src'])}</h2><ul class="src">{''.join(f'<li><a href="{e(z["url"])}" target="_blank" rel="noopener">{e((z.get("title_en") if en else None) or z["title"])}</a></li>' for z in STK['sources'])}</ul>
</div>"""
    jl = ld({"@context": "https://schema.org", "@type": "HowTo", "name": H["t"], "inLanguage": L, "supply": [{"@type": "HowToSupply", "name": nmk(c)} for c in STK["cats"]], "step": [{"@type": "HowToStep", "name": nmk(x), "text": k(x, "p")} for x in STK["stages"]]})
    return head(L, H["t"] + " · GOV RADAR", H["d"], f"/{L}/prepare/", {l: f"/{l}/prepare/" for l in LANGS}, jl) + body + foot(L)

# ---------------------------------------------------------------- home
def opps():
    out = []
    rank = {"high": 0, "medium": 1, "low": 2}
    for iso, d in DATA.items():
        for i, b in enumerate(d.get("biz") or []):
            if isinstance(b, dict):
                be = ((d.get("en") or {}).get("biz") or [None] * 99)
                be = be[i] if i < len(be) and isinstance(be[i], dict) else {}
                out.append({"iso": iso, "fit": b.get("fit"), "ko": b.get("title"), "en": be.get("title") or b.get("title"), "why_ko": b.get("why", ""), "why_en": be.get("why") or b.get("why", ""), "u": d.get("updated", "")})
    out.sort(key=lambda x: x["u"], reverse=True); out.sort(key=lambda x: rank.get(x["fit"], 3))
    return out

def events():
    out = []
    for iso, d in DATA.items():
        for ev in d.get("events") or []:
            if (ev.get("end") or ev.get("date") or "") >= TODAY: out.append({**ev, "iso": iso})
    return sorted(out, key=lambda x: x.get("date", ""))

def earth_section(L):
    keys = ["quake", "tsunami", "volcano", "storm", "space", "asteroid", "weather", "fire", "epidemic"]
    eh = tx(L, "eh")
    cards = "".join(f'<div class="ecard" data-k="{k}"><h3>{e(eh[k])}</h3><div class="eb">…</div></div>' for k in keys)
    agk = tx(L, "ag_k")
    dirl = "".join(f'<div><span class="k">{e(agk.get(a["k"], a["k"]))}</span><a href="{e(a["url"])}" target="_blank" rel="noopener">{e(a["name"])}</a></div>' for a in CT["agencies"]["global"])
    return f'''<section class="band alt" id="earth"><div class="in"><p class="eyebrow">EARTH &amp; SPACE MONITOR</p><h2>{e(tx(L,"eh_h"))}</h2><p class="note">{e(tx(L,"eh_p"))} <span id="eh-at"></span></p>
<div class="earth" id="earthg" data-none="{e(tx(L,"eh_none"))}" data-ld="{e(tx(L,"eh_ld"))}" data-kp="{e(tx(L,"eh_kp"))}">{cards}</div>
<details class="dirw"><summary>{e(tx(L,"eh_dir"))}</summary><div class="dir">{dirl}</div></details></div></section>'''

def foresight_section(L):
    lk = "ko" if L == "ko" else "en"
    play = "".join(f'''<div class="fs-card"><h3>{e(x[lk])}</h3><h4>{e(tx(L,"fs_sig"))}</h4><ul>{"".join(f"<li>{e(i)}</li>" for i in x["sig_"+lk])}</ul><h4>{e(tx(L,"fs_move"))}</h4><ul>{"".join(f"<li>{e(i)}</li>" for i in x["move_"+lk])}</ul><h4>{e(tx(L,"fs_prep"))}</h4><ul>{"".join(f"<li>{e(i)}</li>" for i in x["prep_"+lk])}</ul></div>''' for x in CT["foresight"])
    return f'''<section class="band" id="foresight"><div class="in"><p class="eyebrow">FORESIGHT · PREMIUM</p><h2>{e(tx(L,"fs_h"))}</h2><p class="note">{e(tx(L,"fs_p"))}</p>
<div id="fsweek" class="lock"><b>{e(tx(L,"fs_lock"))}</b><p>{e(tx(L,"fs_week"))} · {e(tx(L,"fs_moves"))}</p><button class="btn pri" data-act="join">{e(T[L]["cta_join"])}</button></div>
<h3 class="pl">{e(tx(L,"fs_play"))}</h3><div class="fs-grid">{play}</div><p class="note">{e(tx(L,"fs_disc"))}</p></div></section>'''

def hotband(L):
    en = L != "ko"; items = ""
    for h in CONF["hotspots"]:
        g = GEO.get(h["id"]) or dict(focus=h["iso"], hl=h["iso"], pts=[])
        items += f'<a href="/{L}/conflict/">{hotmap(g["focus"], g["hl"], g["pts"])}<span><span class="lv {h["level"]}">{ {"war":"WAR" if en else "전쟁","tension":"TENSION" if en else "긴장","watch":"WATCH" if en else "경계"}.get(h["level"],"") }</span> {e(h["en"] if en else h["ko"])}</span></a>'
    return f'<section class="hotband"><div class="in"><h2>{"Hot zones now — verified" if en else "지금 주목할 분쟁 지역 — 검증된 사실만"}</h2><p class="note">{e(CONF["updated"])} · <a href="/{L}/conflict/" style="color:inherit">{"Open conflict watch →" if en else "분쟁 상황판 열기 →"}</a></p><div class="hgrid">{items}</div></div></section>'
# ---- M0 teaser: first FREE_N items public, the rest encrypted for M1+ (private/m/<L>/<file>.json "more")
FREE_N = 2
MORE = {}
MLK = {"ko": ("나머지 {n}건은 M1 분석 회원부터 볼 수 있습니다", "멤버십 보기"),
       "en": ("{n} more — available from M1 membership", "See membership"),
       "es": ("{n} más — disponible desde la membresía M1", "Ver membresía"),
       "fr": ("{n} de plus — accessible dès l'adhésion M1", "Voir l'adhésion"),
       "ar": ("{n} إضافية — متاحة من عضوية M1", "عرض العضوية"),
       "vi": ("Thêm {n} mục — dành cho thành viên M1 trở lên", "Xem gói thành viên"),
       "id": ("{n} lainnya — tersedia mulai keanggotaan M1", "Lihat keanggotaan")}
def mlock(L, f, sid, parts, wrap=("<ul>", "</ul>"), n=FREE_N):
    parts = [x for x in parts if x]
    if not parts: return ""
    h = wrap[0] + "".join(parts[:n]) + wrap[1]
    rest = parts[n:]
    if rest:
        MORE.setdefault((L, f), {})[sid] = wrap[0] + "".join(rest) + wrap[1]
        a, b = MLK.get(L, MLK["en"])
        h += f'<div class="mlock" data-sec="{sid}" data-f="{f}"><span>🔒 {e(a.format(n=len(rest)))}</span> <a href="/{L}/membership/">{e(b)}</a></div>'
    return h

# ---- cyber issues (tools/cyber_data.py; page built by tools/cyber_build.py at /cyber/) ----
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cyber_data as CY
import src_title_en as STE
import win as WIN
import about as ABOUT
import alerts_build as AB
CYB_T = {"ko": ("사이버 공격 — 지금 주목할 사건", "실제 공격과 단순 장애를 구분해 정리했습니다. 유형 12가지, 역대 사건, 가정·기업·정부 준비 사항은 사이버 공격 페이지에 있습니다.", "사이버 공격 전체 보기 →", "이 나라 관련 사이버 사건"),
 "en": ("Cyberattacks — incidents to watch", "Real attacks are separated from plain outages. Twelve kinds of attack, landmark cases and preparation steps are on the cyberattack page.", "See the full cyberattack page →", "Cyber incidents involving this country"),
 "es": ("Ciberataques — incidentes a vigilar", "Separamos ataques reales de simples fallos. Tipos, casos históricos y preparación en la página de ciberataques (en inglés).", "Ver la página completa →", "Incidentes cibernéticos de este país"),
 "fr": ("Cyberattaques — incidents à suivre", "Nous distinguons les vraies attaques des simples pannes. Types, cas marquants et préparation sur la page cyberattaques (en anglais).", "Voir la page complète →", "Incidents cyber concernant ce pays"),
 "ar": ("الهجمات السيبرانية — حوادث تستحق المتابعة", "نفصل الهجمات الحقيقية عن الأعطال العادية. الأنواع والحالات البارزة وخطوات الاستعداد في صفحة الهجمات السيبرانية (بالإنجليزية).", "عرض الصفحة كاملة ←", "حوادث سيبرانية تخص هذه الدولة"),
 "vi": ("Tấn công mạng — sự cố đáng chú ý", "Chúng tôi tách tấn công thật khỏi sự cố thông thường. Các loại tấn công, vụ việc lớn và cách chuẩn bị có trên trang tấn công mạng (tiếng Anh).", "Xem toàn bộ trang →", "Sự cố mạng liên quan đến quốc gia này"),
 "id": ("Serangan siber — insiden yang perlu dicermati", "Kami memisahkan serangan nyata dari gangguan biasa. Jenis serangan, kasus besar dan langkah persiapan ada di halaman serangan siber (bahasa Inggris).", "Lihat halaman lengkap →", "Insiden siber terkait negara ini")}
CYV = {"ko": {"atk": "실제 공격", "susp": "조사 중·의심", "no": "공격 아님", "vuln": "취약점"}, "en": {"atk": "Attack", "susp": "Suspected", "no": "Not an attack", "vuln": "Vulnerability"}}
def cy_url(L): return "/cyber/" if L == "ko" else f"/cyber/{L}/"
def cy_item(L, r):
    i = 0 if L == "ko" else 1; v = CYV["ko" if L == "ko" else "en"]
    return (f'<li><span class="cyb {r[3]}">{e(v[r[3]])}</span> <span class="note">{e(r[0].replace("-", "."))} · {e(r[1][i])}</span><br><b>{e(r[5][i])}</b>'
            f'<span class="note"> — {e(r[7][i])}</span></li>')
CY_CSS = '<style>.cyb{display:inline-block;font-size:12px;font-weight:700;border-radius:999px;padding:3px 8px}.cyb.atk{background:#fde3e6;color:#b3261e}.cyb.susp{background:#fff1d6;color:#8a5a00}.cyb.no{background:#e9edf2;color:#44505e}.cyb.vuln{background:#e1f3fb;color:#0b6a8a}ul.cyl{list-style:none;padding:0;margin:18px 0 0}ul.cyl li{padding:14px 0;border-top:1px solid rgba(0,0,0,.08)}</style>'
def cyber_band(L):
    h, p_, more, _ = CYB_T.get(L) or CYB_T["en"]
    rec = sorted([r for r in CY.REC if r[3] != "vuln"], key=lambda r: r[0], reverse=True)[:6]
    return (f'{CY_CSS}<section class="band" id="cyber"><div class="in"><h2>{e(h)}</h2><p class="note" style="font-size:15px;max-width:46em">{e(p_)}</p>'
            f'<ul class="cyl">{"".join(cy_item(L, r) for r in rec)}</ul><p class="cta"><a class="btn pri" href="{cy_url(L)}">{e(more)}</a></p></div></section>')
def cyber_country(L, iso):
    rs = sorted([r for r in CY.REC if iso in r[2]], key=lambda r: r[0], reverse=True)
    if not rs: return ""
    t = CYB_T.get(L) or CYB_T["en"]
    return CY_CSS + f'<ul class="cyl">{"".join(cy_item(L, r) for r in rs)}</ul><p><a href="{cy_url(L)}">{e(t[2])}</a></p>'

UX = {
 "lockcard": {"ko": "이유·대상 바이어 — 분석 회원 월 20,000원", "en": "Why-now and buyers — analysis member US$20/mo", "es": "Por qué ahora y compradores — miembro de análisis US$20/mes", "fr": "Pourquoi maintenant et acheteurs — membre analyse 20 $ US/mois", "ar": "لماذا الآن والمشترون — عضوية التحليل 20 دولارًا أمريكيًا شهريًا", "vi": "Vì sao lúc này và người mua — hội viên phân tích US$20/tháng", "id": "Alasan dan pembeli — anggota analisis US$20/bulan"},
 "lockhead": {"ko": "나머지 {n}건의 이유·대상 바이어", "en": "Why-now and target buyers for the other {n}", "es": "Por qué ahora y compradores para los otros {n}", "fr": "Pourquoi maintenant et acheteurs cibles pour les {n} autres", "ar": "لماذا الآن والمشترون المستهدفون لـ {n} المتبقية", "vi": "Vì sao lúc này và người mua cho {n} mục còn lại", "id": "Alasan dan target pembeli untuk {n} lainnya"},
 "locknote": {"ko": "무료 회원은 매월 3개국까지 사람이 검수한 요약을 이메일로 받습니다(24시간 안 발송). BUILD 회원은 제한 없이 받습니다.", "en": "Free members get a human-reviewed summary by email for up to 3 countries a month (sent within 24h). BUILD members get them all.", "es": "Los miembros gratuitos reciben por correo un resumen revisado por una persona de hasta 3 países al mes (en 24 h). Los miembros BUILD, todos.", "fr": "Les membres gratuits reçoivent par e-mail un résumé vérifié par une personne pour 3 pays par mois (sous 24 h). Les membres BUILD, tous.", "ar": "يتلقى الأعضاء المجانيون ملخصًا يراجعه شخص لما يصل إلى 3 دول شهريًا عبر البريد (خلال 24 ساعة). أعضاء BUILD يتلقونها كلها.", "vi": "Hội viên miễn phí nhận bản tóm tắt do người kiểm duyệt qua email, tối đa 3 nước mỗi tháng (gửi trong 24 giờ). Hội viên BUILD nhận tất cả.", "id": "Anggota gratis menerima ringkasan yang ditinjau manusia lewat email untuk maksimal 3 negara per bulan (dalam 24 jam). Anggota BUILD menerima semuanya."},
 "lockbtn": {"ko": "분석 회원 월 20,000원으로 전체 보기", "en": "See all — analysis member US$20/mo", "es": "Ver todo — miembro de análisis US$20/mes", "fr": "Tout voir — membre analyse 20 $ US/mois", "ar": "عرض الكل — عضوية التحليل 20 دولارًا أمريكيًا شهريًا", "vi": "Xem tất cả — hội viên phân tích US$20/tháng", "id": "Lihat semua — anggota analisis US$20/bulan"},
 "lockfree": {"ko": "무료로 3개국 요약 받기", "en": "Get 3 countries free", "es": "3 países gratis", "fr": "3 pays gratuits", "ar": "3 دول مجانًا", "vi": "Nhận miễn phí 3 nước", "id": "Gratis 3 negara"},
 "briefh": {"ko": "이 나라 진출 브리프", "en": "Market-entry brief for this country", "es": "Informe de entrada a este país", "fr": "Note d'entrée sur ce marché", "ar": "موجز دخول سوق هذا البلد", "vi": "Bản tóm tắt thâm nhập thị trường nước này", "id": "Ringkasan masuk pasar negara ini"},
 "briefn": {"ko": "정부 과제·입찰·한국 지원·위험을 사람이 검수해 보내 드립니다. 납기는 견적 때 안내합니다(보통 5~10영업일).", "en": "Priorities, tenders, Korean support and risks, reviewed by a person. Turnaround is confirmed with the quote (usually 5–10 business days).", "es": "Prioridades, licitaciones, apoyo coreano y riesgos, revisados por una persona. El plazo se confirma con el presupuesto (normalmente 5–10 días hábiles).", "fr": "Priorités, appels d'offres, soutiens coréens et risques, vérifiés par une personne. Délai confirmé avec le devis (en général 5 à 10 jours ouvrés).", "ar": "الأولويات والمناقصات والدعم الكوري والمخاطر، يراجعها شخص. تُحدَّد مدة التسليم مع عرض السعر (عادة 5–10 أيام عمل).", "vi": "Ưu tiên, gói thầu, hỗ trợ của Hàn Quốc và rủi ro, do người kiểm duyệt. Thời gian giao được xác nhận khi báo giá (thường 5–10 ngày làm việc).", "id": "Prioritas, tender, dukungan Korea, dan risiko, ditinjau manusia. Waktu pengerjaan dikonfirmasi saat penawaran (biasanya 5–10 hari kerja)."},
 "briefb": {"ko": "견적 요청", "en": "Request a quote", "es": "Pedir presupuesto", "fr": "Demander un devis", "ar": "اطلب عرض سعر", "vi": "Yêu cầu báo giá", "id": "Minta penawaran"},
 "lbh": {"es": ("Situación mundial ahora — guerras, conflictos, desastres naturales y brotes, solo hechos verificados", "Las fuentes oficiales se consultan según su programación, con distintas fechas de éxito · Los resúmenes se actualizan tras verificar las fuentes · Una fecha visible no certifica que todos los datos estén al día · Consulte las alertas oficiales"),
         "fr": ("Situation mondiale — guerres, conflits, catastrophes naturelles et épidémies, faits vérifiés uniquement", "Les sources officielles sont consultées selon des calendriers distincts · Les résumés sont actualisés après vérification · L'heure affichée ne garantit pas que toutes les données soient à jour · Vérifiez les alertes officielles"),
         "ar": ("الوضع العالمي الآن — حروب ونزاعات وكوارث طبيعية وأوبئة، حقائق مؤكدة فقط", "تُجمع بيانات الجهات الرسمية وفق جداول مختلفة ويختلف وقت آخر نجاح لكل مصدر · تُحدَّث الملخصات بعد التحقق من الأدلة · الوقت المعروض لا يثبت حداثة جميع البيانات · راجع التحذيرات الرسمية"),
         "vi": ("Tình hình thế giới — chiến tranh, xung đột, thiên tai và dịch bệnh, chỉ sự thật đã kiểm chứng", "Nguồn chính thức được thu thập theo lịch, thời điểm thành công khác nhau · Bản tóm tắt chỉ cập nhật sau khi kiểm chứng nguồn · Thời gian hiển thị không đảm bảo mọi mục đều mới nhất · Hãy kiểm tra cảnh báo chính thức"),
         "id": ("Situasi dunia kini — perang, konflik, bencana alam dan wabah, hanya fakta terverifikasi", "Sumber resmi dikumpulkan sesuai jadwal, dengan waktu keberhasilan berbeda · Ringkasan diperbarui setelah verifikasi bukti · Waktu yang ditampilkan tidak menjamin semua data terbaru · Periksa peringatan resmi")},
 "lbo": {"ko": "공식 기관 원문 바로 보기 →", "en": "Latest official alerts →", "es": "Últimas alertas oficiales →", "fr": "Dernières alertes officielles →", "ar": "أحدث التنبيهات الرسمية ←", "vi": "Cảnh báo chính thức mới nhất →", "id": "Peringatan resmi terbaru →"},
}
def ux(k, L, **kw): return UX[k].get(L, UX[k]["en"]).format(**kw)
WEEK = datetime.date.fromisoformat(TODAY).isocalendar()[1]
def pub_idx(n): return (WEEK % n) if n else 0   # which business opportunity shows its WHY publicly this week
def lockbox(L, iso, n):
    ko = L == "ko"
    return (f'<div class="lockbox"><b>{ux("lockhead", L, n=n)}</b>'
            f'<p class="note">{ux("locknote", L)}</p>'
            f'<p class="cta"><a class="btn pri" href="{P3.paylink(L, "biz", iso)}">{ux("lockbtn", L)}</a> <a class="btn" href="/{L}/unlock/?c={iso}">{ux("lockfree", L)}</a></p></div>')

def C3():
    return dict(e=e, head=head, foot=foot, url=url, flag=flag, nm=nm, DATA=DATA, BY=BY, LANGS=LANGS, TODAY=TODAY, G=G, stl=_stl)

P3._NM = lambda iso, L: nm(iso, L)

RG_H = {"es": "Regiones autónomas y especiales", "fr": "Régions autonomes et à statut spécial", "ar": "المناطق ذات الحكم الذاتي والخاصة", "vi": "Vùng tự trị và đặc biệt", "id": "Wilayah otonom dan khusus"}
RG_P = {"es": "Regiones con parlamento, presupuesto y leyes propias, que lanzan proyectos y licitaciones aparte del gobierno nacional.", "fr": "Régions dotées de leur propre parlement, budget et lois, qui lancent projets et appels d'offres séparément du gouvernement national.", "ar": "مناطق لها برلمان وميزانية وقوانين خاصة، وتطرح مشاريع ومناقصات بمعزل عن الحكومة المركزية.", "vi": "Các vùng có nghị viện, ngân sách và luật riêng, tự triển khai dự án và đấu thầu tách khỏi chính phủ trung ương.", "id": "Wilayah dengan parlemen, anggaran, dan hukum sendiri yang menjalankan proyek dan tender terpisah dari pemerintah pusat."}
def region_block(L):
    rt = tx(L, "rgt"); nd = sum(done(x["iso"]) for x in REGS)
    cards = "".join(f'<a class="flag {"done" if done(x["iso"]) else ""}" data-n="{e((nm(x["iso"],L)+" "+x["en"]+" "+x["ko"]).lower())}" href="{url(L,x["iso"])}">{flag(x["parent"])}<span>{e(nm(x["iso"],L).split(" (")[0])}<small>{e(nm(x["parent"],L))} · {e(rt.get(x["type"], x["type"]))}</small></span></a>'
                    for x in sorted(REGS, key=lambda x: (nm(x["parent"], L), nm(x["iso"], L))))
    h = RG_H.get(L) or tx(L, "rg_h"); para = RG_P.get(L) or tx(L, "rg_p")
    return f'<h3 class="regh" id="regions">{e(h)} <small>{nd}/{len(REGS)}</small></h3><p class="note">{e(para)}</p><div class="grid regs">{cards}</div>'

# Home-page opportunity ideas are curated country research, not a live list of
# verified bids or buyer requests. Do not merge the today's live feed timestamp
# with this prebuilt research count or imply five-minute continuous updates.
BIZ_SNAPSHOT_NOTICE = {
    "ko": "조사·제안 아이디어 · 실시간 입찰 아님",
    "en": "Curated research ideas · not live tenders",
    "es": "Ideas de estudio · no son licitaciones en vivo",
    "fr": "Pistes de recherche · pas des appels d'offres en direct",
    "ar": "أفكار بحثية · ليست مناقصات مباشرة",
    "vi": "Ý tưởng nghiên cứu · không phải gói thầu trực tiếp",
    "id": "Ide riset terkurasi · bukan tender langsung",
}

# Country pages being present, or having an agenda paragraph, is NOT proof
# of independent official-source verification or working live source imports.
# Legacy country completion flags and generated country reports differ; this
# label intentionally describes coverage without asserting verified depth.
COUNTRY_SCOPE_LINE = {
    "ko": "193개국 개요 제공 · 출처 검증 수준은 국가별로 다릅니다",
    "en": "193 country overviews · source verification varies",
    "es": "193 fichas nacionales · verificación variable",
    "fr": "193 fiches pays · vérification variable",
    "ar": "ملفات 193 دولة · يختلف التحقق من المصادر",
    "vi": "Hồ sơ 193 quốc gia · mức xác minh khác nhau",
    "id": "193 profil negara · verifikasi sumber bervariasi",
}
COUNTRY_SCOPE_KPI = {
    "ko": "등록된 국가별 개요 · 검증 수준 상이",
    "en": "Country overviews · verification varies",
    "es": "Fichas de países · verificación variable",
    "fr": "Fiches de pays · vérification variable",
    "ar": "ملفات الدول · مستوى التحقق متفاوت",
    "vi": "Hồ sơ quốc gia · xác minh khác nhau",
    "id": "Profil negara · tingkat verifikasi bervariasi",
}

EARTH_OBSERVATION_HTML = {
    "ko": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>지구 관측 화면</h3><p class=\"note\">공식 기관의 관측 이미지입니다. 동영상이 아닌 스냅샷이며 촬영 시각은 이미지에 표시된 원천 시각을 확인하세요. 지연·중단·야간 화면이 있을 수 있습니다. 재난 대응은 공식 경보를 확인하세요.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"화산 열영상\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>화산 열영상</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"화산 일반 카메라\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>화산 일반 카메라</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"해안 관측\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>해안 관측</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"기상위성 GOES-East · 미주·대서양\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>기상위성 GOES-East · 미주·대서양</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"기상위성 태평양\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>기상위성 태평양</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"북반구 오로라 예측\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>북반구 오로라 예측</strong><small>NOAA SWPC · 예측 모델 · 실제 촬영 아님</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"남반구 오로라 예측\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>남반구 오로라 예측</strong><small>NOAA SWPC · 예측 모델 · 실제 촬영 아님</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">공식 원문 ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>공식 관측 목록</h4><p><strong>50개 관측 항목 · 7개 분야</strong></p><p class=\"note\">기관 원문에서 대상 또는 영상 종류를 선택하세요. 영상·스냅샷·예측·API 안내가 섞여 있으며, 모든 항목이 독립 실시간 영상은 아닙니다.</p><details class=\"earth-group\"><summary>우주·지구<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>ISS 지구 관측 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>ISS 임무 영상 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>ISS 위치 지도 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>지구 전체 위성 관측 ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>화산<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>킬라우에아 용암호 ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>킬라우에아 분화구 다각도 ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>마우나로아 ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>세인트헬렌스 ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>옐로스톤 호수 ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>에트나 ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>스트롬볼리 ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>불카노 ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>기상위성<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>천리안 2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>한반도 적외선 ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>한반도 수증기 ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>한반도 강수·구름 관측 ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>히마와리 지구 전체 ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>히마와리 태풍 관측 ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Meteosat 지구 관측 ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>GOES 적외선 ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>GOES 수증기 ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>해양·해안<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>미국 해안 관측망 ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>해양 부표 카메라 ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>파고·풍속 관측 ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>대서양 위성영상 ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>태평양 위성영상 ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>산불·재난·우주기상<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>세계 산불 준실시간 지도 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>산불 열원 지도 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>산불 연기 위성영상 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>홍수·태풍 위성영상 ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>태양 활동 ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>북반구 오로라 예측 ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>남반구 오로라 예측 ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>극지방<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>모슨 기지 ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>케이시 기지 ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>데이비스 기지 ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>맥쿼리섬 ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>맥머도 기지 ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>남극점 기지 ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>팔머 기지 ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>자연환경·교통<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>루아페후 화산 ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>그랜드캐니언 ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>요세미티 ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>데날리 ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>레이니어산 ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>그랜드티턴 ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>아카디아 ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>싱가포르 교통 이미지 API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>홍콩 교통 이미지 ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>대한민국 교통 CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>",
    "en": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>Earth observation</h3><p class=\"note\">Official observation snapshots, not streaming video. Check the source timestamp on each image; delays, outages and dark night views are possible. Use official warnings for emergency decisions.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"Volcano thermal camera\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Volcano thermal camera</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"Volcano optical camera\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Volcano optical camera</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"Coastal observation\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Coastal observation</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Weather satellite — GOES-East\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Weather satellite — GOES-East</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Weather satellite — GOES-West\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Weather satellite — GOES-West</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"Northern aurora forecast\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Northern aurora forecast</strong><small>NOAA SWPC · Model forecast · not a photograph</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"Southern aurora forecast\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Southern aurora forecast</strong><small>NOAA SWPC · Model forecast · not a photograph</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Official source ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>Official observation directory</h4><p><strong>50 observation items · 7 categories</strong></p><p class=\"note\">Choose the target or product at the source. Includes videos, snapshots, forecasts and API documentation; not 50 separate live feeds.</p><details class=\"earth-group\"><summary>Space &amp; Earth<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>ISS Earth views ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>ISS mission programming ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>ISS tracker ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Global satellite imagery ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>Volcanoes<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Kīlauea lava lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Kīlauea summit cameras ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Mauna Loa ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Mount St. Helens ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Yellowstone Lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Etna ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Stromboli ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Vulcano ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>Weather satellites<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>GK2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Korean Peninsula infrared ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Korean Peninsula water vapor ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Korean Peninsula precipitation &amp; clouds ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Himawari full disk ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Himawari cyclone views ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Meteosat Earth view ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>GOES infrared ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>GOES water vapor ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Ocean &amp; coasts<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>US coastal camera network ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>BuoyCAM network ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Wave &amp; wind observations ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Atlantic satellite imagery ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Pacific satellite imagery ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Fires, hazards &amp; space weather<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Global near-real-time fires ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Active fire detections ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Satellite smoke imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Flood &amp; cyclone imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Solar activity products ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Northern aurora forecast ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Southern aurora forecast ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Polar regions<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Mawson Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Casey Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Davis Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Macquarie Island ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>McMurdo Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>South Pole Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Palmer Station ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>Nature &amp; transport<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Ruapehu volcano ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Grand Canyon ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Yosemite ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Denali ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Mount Rainier ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Grand Teton ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Acadia ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Singapore traffic image API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Hong Kong traffic snapshots ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>Korea traffic CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>",
    "es": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>Observación de la Tierra</h3><p class=\"note\">Imágenes de observación oficiales, no vídeo en directo. Consulte la fecha de cada imagen; puede haber retrasos, interrupciones u oscuridad nocturna. Para emergencias, consulte alertas oficiales.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"Cámara térmica volcánica\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Cámara térmica volcánica</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"Cámara óptica volcánica\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Cámara óptica volcánica</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"Observación costera\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Observación costera</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Satélite meteorológico GOES-East\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Satélite meteorológico GOES-East</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Satélite meteorológico GOES-West\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Satélite meteorológico GOES-West</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"Aurora boreal: previsión\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Aurora boreal: previsión</strong><small>NOAA SWPC · Modelo de previsión · no fotografía</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"Aurora austral: previsión\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Aurora austral: previsión</strong><small>NOAA SWPC · Modelo de previsión · no fotografía</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Fuente oficial ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>Directorio oficial</h4><p><strong>50 elementos · 7 categorías</strong></p><p class=\"note\">Seleccione el producto en la fuente. Incluye vídeos, imágenes, previsiones y documentación API; no son 50 transmisiones independientes.</p><details class=\"earth-group\"><summary>Espacio y Tierra<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS Earth views ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS mission programming ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS tracker ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global satellite imagery ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>Volcanes<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea lava lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea summit cameras ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mauna Loa ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount St. Helens ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yellowstone Lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Etna ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Stromboli ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Vulcano ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>Satélites meteorológicos<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GK2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula infrared ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula water vapor ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula precipitation &amp; clouds ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari full disk ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari cyclone views ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Meteosat Earth view ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES infrared ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES water vapor ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Océanos y costas<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">US coastal camera network ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">BuoyCAM network ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Wave &amp; wind observations ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Atlantic satellite imagery ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Pacific satellite imagery ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Incendios, riesgos y clima espacial<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global near-real-time fires ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Active fire detections ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Satellite smoke imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Flood &amp; cyclone imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Solar activity products ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Northern aurora forecast ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Southern aurora forecast ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Regiones polares<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mawson Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Casey Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Davis Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Macquarie Island ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">McMurdo Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">South Pole Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Palmer Station ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>Naturaleza y transporte<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Ruapehu volcano ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Canyon ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yosemite ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Denali ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount Rainier ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Teton ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Acadia ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Singapore traffic image API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Hong Kong traffic snapshots ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korea traffic CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>",
    "fr": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>Observation de la Terre</h3><p class=\"note\">Images officielles, et non flux vidéo. Vérifiez l'heure de la source : retards, interruptions et obscurité nocturne sont possibles. Consultez les alertes officielles en cas d'urgence.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"Caméra thermique volcanique\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Caméra thermique volcanique</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"Caméra optique volcanique\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Caméra optique volcanique</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"Observation côtière\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Observation côtière</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Satellite météo GOES-East\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Satellite météo GOES-East</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Satellite météo GOES-West\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Satellite météo GOES-West</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"Prévision aurore boréale\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Prévision aurore boréale</strong><small>NOAA SWPC · Prévision du modèle · pas une photo</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"Prévision aurore australe\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Prévision aurore australe</strong><small>NOAA SWPC · Prévision du modèle · pas une photo</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Source officielle ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>Répertoire officiel</h4><p><strong>50 éléments · 7 catégories</strong></p><p class=\"note\">Choisissez le produit à la source. Vidéos, images, prévisions et documentation API ; pas 50 flux indépendants.</p><details class=\"earth-group\"><summary>Espace et Terre<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS Earth views ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS mission programming ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS tracker ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global satellite imagery ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>Volcans<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea lava lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea summit cameras ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mauna Loa ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount St. Helens ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yellowstone Lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Etna ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Stromboli ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Vulcano ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>Satellites météo<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GK2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula infrared ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula water vapor ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula precipitation &amp; clouds ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari full disk ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari cyclone views ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Meteosat Earth view ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES infrared ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES water vapor ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Océans et côtes<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">US coastal camera network ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">BuoyCAM network ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Wave &amp; wind observations ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Atlantic satellite imagery ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Pacific satellite imagery ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Feux, risques et météo spatiale<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global near-real-time fires ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Active fire detections ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Satellite smoke imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Flood &amp; cyclone imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Solar activity products ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Northern aurora forecast ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Southern aurora forecast ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Régions polaires<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mawson Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Casey Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Davis Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Macquarie Island ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">McMurdo Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">South Pole Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Palmer Station ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>Nature et transports<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Ruapehu volcano ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Canyon ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yosemite ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Denali ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount Rainier ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Teton ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Acadia ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Singapore traffic image API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Hong Kong traffic snapshots ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korea traffic CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>",
    "ar": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>رصد الأرض</h3><p class=\"note\">صور رصد رسمية وليست بث فيديو. تحقق من وقت الصورة؛ قد يحدث تأخير أو انقطاع أو ظلام ليلي. اتبع التحذيرات الرسمية في حالات الطوارئ.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"كاميرا حرارية للبركان\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>كاميرا حرارية للبركان</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"كاميرا بصرية للبركان\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>كاميرا بصرية للبركان</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"رصد السواحل\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>رصد السواحل</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"قمر الأرصاد GOES-East\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>قمر الأرصاد GOES-East</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"قمر الأرصاد GOES-West\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>قمر الأرصاد GOES-West</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"توقع الشفق الشمالي\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>توقع الشفق الشمالي</strong><small>NOAA SWPC · توقع نموذجي وليس صورة</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"توقع الشفق الجنوبي\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>توقع الشفق الجنوبي</strong><small>NOAA SWPC · توقع نموذجي وليس صورة</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">المصدر الرسمي ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>دليل الرصد الرسمي</h4><p><strong>50 عنصراً · 7 فئات</strong></p><p class=\"note\">اختر المنتج من المصدر. يتضمن فيديو وصوراً وتوقعات ووثائق API؛ وليس 50 بثاً مستقلاً.</p><details class=\"earth-group\"><summary>الفضاء والأرض<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS Earth views ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS mission programming ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS tracker ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global satellite imagery ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>البراكين<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea lava lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea summit cameras ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mauna Loa ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount St. Helens ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yellowstone Lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Etna ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Stromboli ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Vulcano ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>أقمار الطقس<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GK2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula infrared ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula water vapor ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula precipitation &amp; clouds ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari full disk ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari cyclone views ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Meteosat Earth view ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES infrared ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES water vapor ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>المحيطات والسواحل<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">US coastal camera network ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">BuoyCAM network ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Wave &amp; wind observations ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Atlantic satellite imagery ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Pacific satellite imagery ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>الحرائق والمخاطر والطقس الفضائي<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global near-real-time fires ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Active fire detections ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Satellite smoke imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Flood &amp; cyclone imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Solar activity products ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Northern aurora forecast ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Southern aurora forecast ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>المناطق القطبية<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mawson Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Casey Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Davis Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Macquarie Island ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">McMurdo Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">South Pole Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Palmer Station ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>الطبيعة والنقل<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Ruapehu volcano ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Canyon ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yosemite ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Denali ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount Rainier ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Teton ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Acadia ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Singapore traffic image API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Hong Kong traffic snapshots ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korea traffic CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>",
    "vi": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>Quan sát Trái Đất</h3><p class=\"note\">Ảnh quan sát chính thức, không phải video trực tiếp. Kiểm tra thời gian trên ảnh; có thể chậm, gián đoạn hoặc tối vào ban đêm. Khi khẩn cấp, xem cảnh báo chính thức.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"Camera nhiệt núi lửa\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Camera nhiệt núi lửa</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"Camera quang học núi lửa\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Camera quang học núi lửa</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"Quan sát bờ biển\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Quan sát bờ biển</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Vệ tinh thời tiết GOES-East\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Vệ tinh thời tiết GOES-East</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Vệ tinh thời tiết GOES-West\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Vệ tinh thời tiết GOES-West</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"Dự báo cực quang Bắc\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Dự báo cực quang Bắc</strong><small>NOAA SWPC · Dự báo mô hình · không phải ảnh chụp</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"Dự báo cực quang Nam\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Dự báo cực quang Nam</strong><small>NOAA SWPC · Dự báo mô hình · không phải ảnh chụp</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Nguồn chính thức ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>Danh mục quan sát chính thức</h4><p><strong>50 mục · 7 nhóm</strong></p><p class=\"note\">Chọn sản phẩm tại nguồn. Gồm video, ảnh, dự báo và tài liệu API; không phải 50 luồng riêng biệt.</p><details class=\"earth-group\"><summary>Không gian và Trái Đất<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS Earth views ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS mission programming ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS tracker ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global satellite imagery ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>Núi lửa<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea lava lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea summit cameras ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mauna Loa ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount St. Helens ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yellowstone Lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Etna ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Stromboli ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Vulcano ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>Vệ tinh thời tiết<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GK2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula infrared ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula water vapor ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula precipitation &amp; clouds ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari full disk ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari cyclone views ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Meteosat Earth view ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES infrared ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES water vapor ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Đại dương và bờ biển<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">US coastal camera network ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">BuoyCAM network ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Wave &amp; wind observations ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Atlantic satellite imagery ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Pacific satellite imagery ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Cháy rừng, thiên tai và thời tiết không gian<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global near-real-time fires ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Active fire detections ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Satellite smoke imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Flood &amp; cyclone imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Solar activity products ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Northern aurora forecast ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Southern aurora forecast ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Vùng cực<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mawson Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Casey Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Davis Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Macquarie Island ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">McMurdo Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">South Pole Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Palmer Station ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>Thiên nhiên và giao thông<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Ruapehu volcano ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Canyon ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yosemite ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Denali ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount Rainier ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Teton ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Acadia ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Singapore traffic image API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Hong Kong traffic snapshots ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korea traffic CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>",
    "id": "<div class=\"card\" id=\"global-live-radar\"><style>#global-live-radar{margin:18px 0;padding:clamp(14px,2.4vw,28px);font-family:var(--f);background:var(--hc-bg2,#f5f6f8);color:var(--hc-ink,#0b1526);border:1px solid var(--hc-line,#e3e7ed);border-radius:14px}#global-live-radar>.eyebrow{color:var(--hc-gold,#b7800f);font-weight:700;letter-spacing:.12em}#global-live-radar>h3{font-size:clamp(21px,2.5vw,29px);margin:0 0 8px}#global-live-radar .note{color:var(--hc-ink2,#4a5568);overflow-wrap:anywhere}#global-live-radar .earth-visuals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}#global-live-radar .earth-view{margin:0;min-width:0;overflow:hidden;border:1px solid var(--hc-line,#e3e7ed);border-radius:10px;background:#fff;color:var(--hc-ink,#0b1526)}#global-live-radar .earth-view img{display:block;width:100%;aspect-ratio:4/3;object-fit:contain;background:#101820;color:#fff}#global-live-radar .earth-view figcaption{padding:12px 14px;overflow-wrap:anywhere}#global-live-radar .earth-view small,#global-live-radar .earth-link small{display:block;color:var(--hc-ink2,#4a5568);font-size:12px}#global-live-radar .earth-view a,#global-live-radar .earth-link{color:inherit}#global-live-radar .earth-view figcaption>a{display:inline-block;margin-top:5px;color:#705005;text-decoration:underline}#global-live-radar .earth-directory{margin-top:22px;border-top:1px solid var(--hc-line,#e3e7ed);padding-top:18px}#global-live-radar .earth-directory h4{font-size:19px;margin:0}#global-live-radar .earth-group{margin:8px 0;background:#fff;border:1px solid var(--hc-line,#e3e7ed);border-radius:8px}#global-live-radar .earth-group summary{cursor:pointer;padding:13px 15px;font-weight:700;overflow-wrap:anywhere}#global-live-radar .earth-group summary span{float:inline-end;color:#705005;font-size:12px}#global-live-radar .earth-link-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:0 12px 12px}#global-live-radar .earth-link{display:block;min-width:0;padding:10px 12px;background:var(--hc-bg2,#f5f6f8);border-radius:6px;text-decoration:none;overflow-wrap:anywhere}#global-live-radar .earth-link:hover{text-decoration:underline}@media(max-width:760px){#global-live-radar .earth-visuals{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}@media(max-width:460px){#global-live-radar .earth-visuals,#global-live-radar .earth-link-grid{grid-template-columns:1fr}}</style><p class=\"eyebrow\">WMM EARTH LIVE MONITOR</p><h3>Observasi Bumi</h3><p class=\"note\">Gambar observasi resmi, bukan video langsung. Periksa waktu pada gambar; keterlambatan, gangguan, dan gelap malam dapat terjadi. Untuk keadaan darurat, ikuti peringatan resmi.</p><div class=\"earth-visuals\"><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/observatories/hvo/cams/F1cam/images/M.jpg\" alt=\"Kamera termal gunung api\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Kamera termal gunung api</strong><br><small>USGS / HVO · F1cam</small><br><a href=\"https://www.usgs.gov/media/webcams/f1cam-kilauea-summit-thermal-west-rim-summit-caldera-looking-southeast\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://volcanoes.usgs.gov/cams/V2cam/images/M.jpg\" alt=\"Kamera optik gunung api\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Kamera optik gunung api</strong><br><small>USGS / HVO · V2cam</small><br><a href=\"https://www.usgs.gov/media/webcams/v2cam-kilauea-volcano-hawaii-east-halemaumau-crater\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cmgp-coastcam.s3-us-west-2.amazonaws.com/cameras/dreaminn/latest/c1_snap.jpg\" alt=\"Observasi pesisir\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Observasi pesisir</strong><br><small>USGS / CoastCam · Santa Cruz</small><br><a href=\"https://www.usgs.gov/media/webcams/santa-cruz-main-beach-video-camera-1-snapshot\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES19/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Satelit cuaca GOES-East\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Satelit cuaca GOES-East</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-East</small><br><a href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://cdn.star.nesdis.noaa.gov/GOES18/ABI/FD/GEOCOLOR/678x678.jpg\" alt=\"Satelit cuaca GOES-West\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Satelit cuaca GOES-West</strong><br><small>CIRA / NOAA NESDIS STAR · GOES-West</small><br><a href=\"https://goes.noaa.gov/fulldisk.php?sat=G18\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/north/latest.jpg\" alt=\"Prakiraan aurora utara\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Prakiraan aurora utara</strong><small>NOAA SWPC · Prakiraan model · bukan foto</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure><figure class=\"earth-view\"><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><img src=\"https://services.swpc.noaa.gov/images/animations/ovation/south/latest.jpg\" alt=\"Prakiraan aurora selatan\" loading=\"lazy\" decoding=\"async\" referrerpolicy=\"no-referrer\"></a><figcaption><strong>Prakiraan aurora selatan</strong><small>NOAA SWPC · Prakiraan model · bukan foto</small><a href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\">Sumber resmi ↗</a></figcaption></figure></div><div id=\"earth-observation-directory\" class=\"earth-directory\"><h4>Direktori observasi resmi</h4><p><strong>50 item · 7 kategori</strong></p><p class=\"note\">Pilih produk di sumber. Mencakup video, gambar, prakiraan dan dokumentasi API; bukan 50 siaran terpisah.</p><details class=\"earth-group\"><summary>Antariksa dan Bumi<span>4</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS Earth views ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.nasa.gov/live/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS mission programming ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://esrs.jsc.nasa.gov/Tools/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">ISS tracker ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global satellite imagery ↗</strong><small>NASA</small></a></div></details><details class=\"earth-group\"><summary>Gunung api<span>8</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/kilauea/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea lava lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://hvo.wr.usgs.gov/cams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Kīlauea summit cameras ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/volcanoes/mauna-loa/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mauna Loa ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount St. Helens ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.usgs.gov/programs/VHP/multimedia/webcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yellowstone Lake ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ct.ingv.it/sezioniesterne/webcam/WebcamEtna.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Etna ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Stromboli ↗</strong><small>INGV</small></a><a class=\"earth-link\" href=\"https://www.ingv.it/en/real-time-data-volcanoes-maps\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Vulcano ↗</strong><small>INGV</small></a></div></details><details class=\"earth-group\"><summary>Satelit cuaca<span>9</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GK2A ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula infrared ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/w/weather/satellite/gk2a.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula water vapor ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.weather.go.kr/wgis-nuri/html/map.html\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korean Peninsula precipitation &amp; clouds ↗</strong><small>KMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari full disk ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.data.jma.go.jp/mscweb/data/himawari/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Himawari cyclone views ↗</strong><small>JMA</small></a><a class=\"earth-link\" href=\"https://www.eumetsat.int/real-time-imagery/earth-view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Meteosat Earth view ↗</strong><small>EUMETSAT</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES infrared ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.star.nesdis.noaa.gov/GOES/fulldisk.php?sat=G19\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">GOES water vapor ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Laut dan pesisir<span>5</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.usgs.gov/coastcams\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">US coastal camera network ↗</strong><small>USGS</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/buoycams.shtml\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">BuoyCAM network ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.ndbc.noaa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Wave &amp; wind observations ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Atlantic satellite imagery ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://ocean.weather.gov/shtml/satellite_imagery.php\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Pacific satellite imagery ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Kebakaran, bahaya dan cuaca antariksa<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Global near-real-time fires ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://firms.modaps.eosdis.nasa.gov/map/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Active fire detections ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Satellite smoke imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://worldview.earthdata.nasa.gov/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Flood &amp; cyclone imagery ↗</strong><small>NASA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Solar activity products ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Northern aurora forecast ↗</strong><small>NOAA</small></a><a class=\"earth-link\" href=\"https://www.spaceweather.gov/products/aurora-30-minute-forecast\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Southern aurora forecast ↗</strong><small>NOAA</small></a></div></details><details class=\"earth-group\"><summary>Wilayah kutub<span>7</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mawson Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Casey Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Davis Station ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.antarctica.gov.au/antarctic-operations/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Macquarie Island ↗</strong><small>Australian Antarctic Program</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/mcmwebcam.cfm\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">McMurdo Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/spwebcam.cfm?t=0\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">South Pole Station ↗</strong><small>USAP</small></a><a class=\"earth-link\" href=\"https://www.usap.gov/videoclipsandmaps/palwebcam.cfm?t=1\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Palmer Station ↗</strong><small>USAP</small></a></div></details><details class=\"earth-group\"><summary>Alam dan transportasi<span>10</span></summary><div class=\"earth-link-grid\"><a class=\"earth-link\" href=\"https://www.geonet.org.nz/volcano/monitoring/ruapehu\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Ruapehu volcano ↗</strong><small>GeoNet</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Canyon ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Yosemite ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Denali ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Mount Rainier ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Grand Teton ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://www.nps.gov/features/ard/webcams/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Acadia ↗</strong><small>NPS</small></a><a class=\"earth-link\" href=\"https://data.gov.sg/datasets/d_6cdb6b405b25aaaacbaf7689bcc6fae0/view\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Singapore traffic image API ↗</strong><small>LTA</small></a><a class=\"earth-link\" href=\"https://data.gov.hk/en-data/dataset/hk-td-tis_2-traffic-snapshot-images\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Hong Kong traffic snapshots ↗</strong><small>Transport Department</small></a><a class=\"earth-link\" href=\"https://www.data.go.kr/data/15040466/openapi.do\" target=\"_blank\" rel=\"noopener noreferrer\"><strong lang=\"en\">Korea traffic CCTV API ↗</strong><small>MOLIT</small></a></div></details></div></div>"
}

def global_live_radar(L):
    return EARTH_OBSERVATION_HTML.get(L, EARTH_OBSERVATION_HTML['en'])

def home(L):
    t = T[L]; path = f"/{L}/"; alts = {l: f"/{l}/" for l in LANGS}
    n_done = sum(done(i) for i in BY if not is_reg(i)); n_t = sum(len(DATA.get(i, {}).get("tenders") or []) for i in BY)
    _tn = P3._today_n()[0].get("open")
    if isinstance(_tn, int): n_t = _tn   # same number the live refresh shows (open tenders in the daily feed), not only those in country reports
    O = opps(); n_b = len(O); last = max([max(d.get("updated", "") or "", ((d.get("risk") or {}).get("checked") or "")) for d in DATA.values()] or [""])
    # 최근 갱신: 국가 자료뿐 아니라 매일 자동 갱신(data 브랜치 feeds/today.json)의 날짜도 반영 — JS를 못 읽는 검색엔진·AI도 최신 날짜를 보게 (2026-11-22)
    try:
        _td = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_branch", "feeds", "today.json"), encoding="utf-8"))
        _u = datetime.datetime.fromisoformat(str(_td.get("updated", "")).replace("Z", "+00:00")) + datetime.timedelta(hours=9)
        last = max(last, _u.strftime("%Y-%m-%d"))
    except Exception:
        pass
    regions = "".join(f'<button class="chip" data-r="{k}">{e(v)}</button>' for k, v in t["regions"].items())
    grid = "".join(f'<a class="flag {"done" if done(c["iso"]) else ""}" data-r="{c["r"]}" data-n="{e((nm(c["iso"],L)+" "+c["en"]+" "+c["ko"]).lower())}" href="{url(L,c["iso"])}">{flag(c["iso"])}<span>{e(nm(c["iso"],L))}</span>{f"<i class=rk data-l={lvl(c[chr(105)+chr(115)+chr(111)])}></i>" if lvl(c["iso"]) in ("high","medium") else ""}</a>'
                   for c in sorted(META, key=lambda c: nm(c["iso"], L)))
    lk = "ko" if L == "ko" else "en"
    board = "".join(f'<a class="opp{"" if j < 6 else " lk"}" href="{url(L,o["iso"])+"#biz" if j < 6 else P3.paylink(L, "biz", o["iso"])}"><span class="who">{flag(o["iso"])} {e(nm(o["iso"],L))}{" <i class=fit>"+e(t["fit"])+"</i>" if o["fit"]=="high" else ""}</span><b>{e(o[lk])}</b><span class="note">{e(o["why_"+lk][:120]) if j < 6 else ("🔒 이유·대상 바이어 — 분석 회원 월 20,000원" if L=="ko" else "🔒 Why-now & buyers — analysis member US$20/mo")}</span></a>' for j, o in enumerate(O[:24]))
    evs = events()[:12]
    evh = mlock(L, "_home", "events", [f'<a class="ev" href="{e(x["url"]) if x.get("url") else url(L,x["iso"])}"{' target="_blank" rel="noopener"' if x.get("url") else ""}><span class="d">{e(x.get("date","")[5:].replace("-","/"))}</span><span>{flag(x["iso"])} <b>{e(x.get("title_en") if L!="ko" and x.get("title_en") else x.get("title"))}</b><br><span class="note">{e(_evo(x, L))}</span></span></a>' for x in evs], ('<div class="evs">', "</div>"), n=3) or '<p class="note">—</p>'
    plans = "".join(f'<div class="plan{" mid" if a.startswith("BUILD M2") else ""}"><span class="tier">{e(a)}</span><b class="price">{e(b)}</b><p>{e(c)}</p></div>' for i, (a, b, c) in enumerate(PLANS[L]))
    jl = ld({"@context": "https://schema.org", "@type": "WebSite", "name": "GOV RADAR", "url": BASE + "/", "inLanguage": L, "publisher": ORG, "description": t["desc_home"]})
    return head(L, t["title_home"], t["desc_home"], path, alts, jl + JSVM + '<script src="/assets/hotmap.js" defer></script>') + f"""
<section class="hero"><div class="in"><div>
<p class="eb"><i class="live"></i>{e(COUNTRY_SCOPE_LINE.get(L, COUNTRY_SCOPE_LINE["en"]))}</p>
<h1>{e(t['tagline']).replace('정부가 ','정부가<br>',1)}</h1><p class="lede">{e(t['lede']).replace('모았습니다. ','모았습니다.<br>',1)}</p>
{hsearch(L)}{purpose3(L)}
<p class="byline"><img src="/assets/emblem.png" alt="" width="24" height="24">WORLD MAKING MEMBERS × GCSME</p></div>
<a class="hradar" href="#map" aria-label="GOV RADAR"><span class="hp"></span><span class="hp p2"></span><img src="/assets/govradar-logo.webp" alt="GOV RADAR" width="640" height="709"><span class="hsw"></span><span class="hbl b1"></span><span class="hbl b2"></span><span class="hbl b3"></span><span class="hbl b4"></span>{"".join(f'<span class="htg t{i+1}">{x}</span>' for i, x in enumerate((["🇻🇳 정부 사업", "🇰🇪 입찰 마감 D-7", "🇸🇦 ODA", "🌐 세계은행 공고"] if L=="ko" else ["🇻🇳 Programmes", "🇰🇪 Tender D-7", "🇸🇦 Aid projects", "🌐 World Bank"])))}</a>
<div class="kpis"><div><b>{n_done}<small>/193</small></b><span>{e(COUNTRY_SCOPE_KPI.get(L, COUNTRY_SCOPE_KPI["en"]))}</span></div><div><b id="kp-t">—</b><span>{e(t['k_tend'])}</span></div><div><b>{n_b}</b><span>{e(t['k_biz'])}</span><small>{e(BIZ_SNAPSHOT_NOTICE.get(L, BIZ_SNAPSHOT_NOTICE["en"]))}</small></div><div><b id="kp-u">—</b><span>{e(t['k_last'])}</span></div></div><script>/* live numbers from the daily no-AI refresh (data/feeds/today.json): open tenders and refresh date */fetch("https://raw.githubusercontent.com/leedukyoung74-wq/govradar-site/data/feeds/today.json",{{cache:"no-store"}}).then(function(r){{return r.ok?r.json():null}}).then(function(d){{if(!d||!d.n)return;var stamp=Date.parse(String(d.updated||""));var age=Date.now()-stamp;if(!Number.isFinite(stamp)||age< -300000||age>108000000)return;var a=document.getElementById("kp-t"),b=document.getElementById("kp-u");if(a&&Number.isInteger(d.n.open)&&d.n.open>=0)a.textContent=new Intl.NumberFormat("{L}"==="ar"?"ar-u-nu-latn":"{L}").format(d.n.open);var u=new Date(String(d.updated||""));if(b&&!isNaN(u)){{var k=new Date(u.getTime()+9*3600e3);b.textContent=(k.getUTCMonth()+1)+"/"+k.getUTCDate()}}}}).catch(function(){{}})</script>
</div></section>
{ticker(L)}
{P3.today_band(L)}
<section class="band alt" id="deadlines"><div class="in"><h2>{"마감이 다가오는 입찰" if L=="ko" else "Tenders closing soon"}</h2><p class="note">{"원문 공고 기준 · 분야별로 보려면 입찰·마감 보드로" if L=="ko" else "Dates from the original notices · filter by field on the tender board"}</p>{P3.deadline_board(L, C3(), limit=6, home=True)}<p class="cta"><a class="btn" href="/{L}/mdb/#past">{P3.pt("all", L)}</a></p><p class="cta"><a class="btn pri" href="/{L}/mdb/#deadlines">{"입찰·마감 보드 전체 보기" if L=="ko" else "Open the full tender board"}</a> <button class="btn" data-auth="signup">{e(t['cta_join'])}</button></p></div></section>
{WIN.win_band(L, C3())}
<section class="band" id="board"><div class="in"><h2>{e(t['board_h'])}</h2><p class="note">{e(t['board_p'])}</p><div class="board">{board}</div></div></section>
{sample_band(L)}
<section class="band" id="map"><div class="in"><h2>{e(t['map_h'])}</h2>
{global_live_radar(L)}
<div class="mapbox"><div id="wmap" data-lang="{L}"></div></div>
<div class="filters"><input id="q" type="search" autocomplete="off" list="qlist" placeholder="{e(t['search'])}" aria-label="{e(t['search'])}"><datalist id="qlist">{"".join(f'<option value="{e(nm(c["iso"],L))}">' for c in sorted(META, key=lambda c: nm(c["iso"], L)))}</datalist><button class="chip on" data-r="ALL">{e(t['all'])}</button>{regions}</div>
<div class="gwrap" id="gwrap"><div class="grid" id="grid">{grid}</div></div><p class="cta"><button class="btn" type="button" id="gmore" data-a="{e(GM.get(L, GM['en'])[0])}" data-b="{e(GM.get(L, GM['en'])[1])}">{e(GM.get(L, GM['en'])[0])}</button></p>{region_block(L)}</div></section>
<section class="band alt" id="world-now"><div class="in">{liveboard(L, "home")}<p class="cta"><a class="btn" href="/{L}/conflict/">{"전쟁·분쟁·자연재해·감염병 상황판 전체 보기" if L=="ko" else "Open the full war, disaster & outbreak board"}</a> {hz_link(L)}{' <a class="btn" href="/signals/">이코노미스트 표지·심슨·7인 전망 읽기 →</a>' if L=="ko" else f' <a class="btn" href="/signals/en/">Economist covers, Simpsons claims &amp; seven outlooks →</a>'}</p></div></section>
{hz_band(L)}
{cyber_band(L)}
{ready_band(L)}
{P3.edge_html(L)}{P3.access_html(L)}
<section class="band segband"><div class="in"><h2>{"이런 분들이 여기서 사업을 만듭니다" if L=="ko" else "Who does business here"}</h2>{P3.segments_html(L, L=="ko")}<p class="cta"><a class="btn pri" href="/{L}/solutions/">{"분야별로 무엇을 얻는지 보기" if L=="ko" else "See what each sector offers"}</a> <a class="btn" href="/{L}/individuals/">{"개인으로 참여하기" if L=="ko" else "Join as an individual"}</a> <a class="btn" href="/{L}/pricing/">{"주문·요금" if L=="ko" else "Orders & pricing"}</a></p></div></section>
<section class="band" id="events"><div class="in"><h2>{e(t['ev_h'])}</h2>{evh}</div></section>{ORGS.html(L)}

""" + foot(L)

# ---------------------------------------------------------------- feeds, widget, sitemap
def rss(L, key=None):
    t = T[L]; lk = "ko" if L == "ko" else "en"; items = []
    kws = [k.lower() for k in INDUSTRIES[key][2]] if key else None
    for iso, d in DATA.items():
        if not done(iso): continue
        for kind, arr in (("tender", G(d, "tenders", L)), ("biz", G(d, "biz", L)), ("oda", G(d, "oda", L))):
            for x in arr or []:
                if not isinstance(x, dict): continue
                txt = json.dumps(x, ensure_ascii=False).lower()
                if kws and not any(k in txt for k in kws): continue
                items.append((d.get("updated", TODAY), iso, kind, x))
    items.sort(key=lambda z: z[0], reverse=True)
    def it(u, iso, kind, x):
        link = BASE + url(L, iso) + {"tender": "#tenders", "biz": "#biz", "oda": "#oda"}[kind]
        title = f"[{nm(iso, L)}] {x.get('title','')}"
        dsc = x.get("detail") or (f"{t['deadline']} {x.get('deadline')}" if x.get("deadline") else "")
        pub = datetime.datetime.strptime(u or TODAY, "%Y-%m-%d").strftime("%a, %d %b %Y 00:00:00 +0900")
        return f"<item><title>{e(title)}</title><link>{link}</link><guid isPermaLink=\"false\">{e(iso+kind+x.get('title',''))}</guid><pubDate>{pub}</pubDate><description>{e(dsc)}</description></item>"
    ttl = "GOV RADAR" + (f" · {INDUSTRIES[key][0 if L=='ko' else 1]}" if key else "")
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{e(ttl)}</title><link>{BASE}/{L}/</link><description>{e(t["desc_home"])}</description><language>{L}</language>{"".join(it(*z) for z in items[:80])}</channel></rss>'

def feeds_page(L):
    t = T[L]; fl = "ko" if L == "ko" else "en"
    rows = f'<li><a href="/feeds/{fl}/all.xml">GOV RADAR · ALL</a></li>' + "".join(f'<li><a href="/feeds/{fl}/{k}.xml">{e(v[0] if fl=="ko" else v[1])}</a></li>' for k, v in INDUSTRIES.items())
    return head(L, t["feed"] + " | GOV RADAR", t["desc_home"], f"/{L}/feeds/", {l: f"/{l}/feeds/" for l in LANGS}) + f'<section class="band"><div class="in"><h1>{e(t["feed"])}</h1><ul class="feeds">{rows}</ul><p class="note">RSS → LinkedIn · Naver Blog · Slack · Teams · Feedly</p></div></section>' + foot(L)

def embed_page(L):
    t = T[L]
    code1 = f'<iframe src="{BASE}/widget/?lang={L}" style="width:100%;height:520px;border:0" loading="lazy" title="GOV RADAR"></iframe>'
    code2 = f'<script src="{BASE}/embed.js" data-lang="{L}" data-industry="ai-digital" async></script>'
    return head(L, t["embed"] + " | GOV RADAR", t["desc_home"], f"/{L}/embed/", {l: f"/{l}/embed/" for l in LANGS}) + f"""<section class="band"><div class="in"><h1>{e(t['embed'])}</h1>
<p>iframe</p><pre class="code">{e(code1)}</pre><p>script (?lang= ko/en/es/fr/ar/vi/id · ?industry= {', '.join(INDUSTRIES)} · ?iso= VN)</p><pre class="code">{e(code2)}</pre>
<iframe src="/widget/?lang={L}" style="width:100%;height:520px;border:1px solid #ddd;border-radius:12px" title="preview"></iframe></div></section>""" + foot(L)

def account_page(L):
    ko = L == "ko"; t = T[L]
    lab = (lambda k, e_: k if ko else e_)
    inds = "".join(f'<label class="chk"><input type="checkbox" name="ind" value="{k}"> {e(v[0] if ko else v[1])}</label>' for k, v in INDUSTRIES.items())
    return head(L, t["member_area"] + " | GOV RADAR", t["desc_home"], f"/{L}/account/", {l: f"/{l}/account/" for l in LANGS}) + f"""<section class="band"><div class="in acct">
<h1>{e(t['member_area'])}</h1>
<div id="acct-out"><p class="note">{e(t['members_only'])}</p><p><button class="btn pri" data-auth="login">{e(AT[L]['login'])}</button> <button class="btn" data-auth="signup">{e(AT[L]['signup'])}</button></p></div>
<div id="acct-in" hidden><p><b id="acct-st"></b> · <span class="lv watch" id="acct-tier"></span> <button class="btn sm" id="acct-logout" type="button">{e(t['logout'])}</button></p>
<p class="note">{lab('등급 변경·결제는 leedukyoung74@gmail.com 으로 문의하세요. 등급은 다음 로그인 때 반영됩니다.','To change plan or pay, contact leedukyoung74@gmail.com. Plan changes apply at your next sign-in.')}</p>
<p><a class="btn pri" href="/{L}/request/">{lab('분석 의뢰하기 (4가지)','Request an analysis (4 types)')}</a></p><h3>{lab('내 입찰 관심 목록','My watchlist')}</h3><ul id="acct-watch"></ul><h3>{lab('관심 나라','Followed countries')}</h3><p id="acct-follow" class="note">—</p></div>
<form id="acct" hidden>
<label>{lab('회사명','Company')}<input name="company"></label>
<fieldset><legend>{lab('관심 분야 (알림 기준)','Industries (for alerts)')}</legend><div class="chks">{inds}</div></fieldset>
<div class="two"><label>{lab('연 매출 (억 원)','Revenue (KRW 100M)')}<input name="revenue_100m" type="number" min="0"></label><label>{lab('업력 (년)','Years in business')}<input name="years" type="number" min="0"></label></div>
<div class="two"><label>{lab('해외·공공 실적 (건)','Public / overseas projects')}<input name="projects" type="number" min="0"></label><label>{lab('직원 수','Employees')}<input name="employees" type="number" min="0"></label></div>
<label>{lab('보유 인증 (쉼표로)','Certifications (comma-separated)')}<input name="certs"></label>
<fieldset><legend>{lab('알림 받는 방법','Alert channels')}</legend>
<label class="chk"><input type="checkbox" name="alert_email" checked> {lab('이메일 (새 기회·마감 D-7/D-3)','Email (new opportunities, D-7/D-3 deadlines)')}</label>
<p class="note">{lab('유료 회원은 관심 나라 요약과 마감 임박 입찰을 이메일로 받습니다(담당자 검수 후 발송, 주 1회 목표). 카카오톡·Slack 알림은 준비 중입니다.','Paid members get an email with their countries and tenders closing soon (sent after staff review, aiming for once a week). KakaoTalk and Slack alerts are coming later.')}</p>
<label class="chk"><input type="checkbox" name="marketing_consent"> {lab('[선택] 맞춤 사업 기회·행사 등 광고성 정보 수신에 동의합니다 (언제든 철회 가능)','[Optional] I agree to receive promotional information about matching opportunities and events (withdraw any time)')}</label>
</fieldset>
<button class="btn pri" type="submit">{lab('저장','Save')}</button><p class="note" id="acct-msg"></p></form></div></section>""" + foot(L)

def widget():
    return """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>GOV RADAR widget</title>
<link rel="stylesheet" href="%s"><style>
body{margin:0;font-family:"NEXON Lv1 Gothic OTF","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;background:#0a0a0a;color:#f2f2ef}
header{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid #2b2b2a}header img{height:30px}header a{margin-left:auto;color:#f2f2ef;font-size:12px}
ul{list-style:none;margin:0;padding:6px 0}li a{display:flex;gap:10px;align-items:flex-start;padding:10px 14px;color:#f2f2ef;text-decoration:none;border-bottom:1px solid #1d1d1c}li a:hover{background:#151515}
.fi{width:1.4em;line-height:1em;margin-top:3px;flex:none}small{display:block;color:#9a9a96;font-size:12px}b.t{font-size:14px}
</style></head><body><header><img src="/assets/logo-h.webp" alt="GOV RADAR" style="width:auto;height:30px;filter:none"><a id="more" href="/" target="_blank" rel="noopener">→</a></header><p id="source-disclaimer" role="note" style="margin:12px 14px;color:#e8c78f;font-size:12px"></p><ul id="l"></ul>
<script>
const p=new URLSearchParams(location.search),L=p.get("lang")||"ko",ind=p.get("industry"),iso=(p.get("iso")||"").toUpperCase();
document.getElementById("more").href="/"+L+"/";
const warning={ko:"조사 후보: 개별 공식 공고·신청기한 미검증",en:"Research candidates: official notices and deadlines not verified",es:"Candidatos de investigación: avisos y plazos sin verificar",fr:"Pistes de recherche : avis et échéances non vérifiés",ar:"فرص للبحث فقط: الإعلانات والمواعيد الرسمية غير مؤكدة",vi:"Mục tham khảo: chưa xác minh thông báo và hạn nộp chính thức",id:"Kandidat riset: pengumuman dan tenggat resmi belum diverifikasi"};
document.getElementById("source-disclaimer").textContent=warning[L]||warning.en;
fetch("/data/opps.json").then(r=>r.json()).then(o=>{let a=o.items;if(iso)a=a.filter(x=>x.iso===iso);if(ind)a=a.filter(x=>(x.ind||[]).includes(ind));
 if(o.automated_customer_alerts_allowed!==false||o.verified_official_notice_count!==0||o.index_kind!=="unverified_country_brief_candidates")throw new Error("unverified_opportunity_index_policy_mismatch");
 const lk=L==="ko"?"ko":"en";document.getElementById("l").innerHTML=a.slice(0,12).map(x=>`<li><a href="/${L}/${x.slug}/#${x.kind}" target="_blank" rel="noopener"><span class="fi fi-${x.iso.toLowerCase()}"></span><span><b class="t"></b><small></small></span></a></li>`).join("");
 [...document.querySelectorAll("#l li")].forEach((li,i)=>{const x=a[i];li.querySelector(".t").textContent=x[lk]||x.en;li.querySelector("small").textContent=(x.official_notice_verified===false?"⚠ ":"")+(x.names[L]||x.names.en)+(x.official_notice_verified===true&&x.deadline?" · "+x.deadline:"")})});
</script></body></html>""" % FLAGCSS

def embed_js():
    return """(function(){var s=document.currentScript,L=s.getAttribute('data-lang')||'ko',ind=s.getAttribute('data-industry')||'',iso=s.getAttribute('data-iso')||'',h=s.getAttribute('data-height')||'520';
var f=document.createElement('iframe');f.src='%s/widget/?lang='+encodeURIComponent(L)+(ind?'&industry='+encodeURIComponent(ind):'')+(iso?'&iso='+encodeURIComponent(iso):'');
f.style.cssText='width:100%%;height:'+h+'px;border:0;border-radius:12px';f.loading='lazy';f.title='GOV RADAR';s.parentNode.insertBefore(f,s.nextSibling);})();""" % BASE

def build():
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT + "/assets"); os.makedirs(OUT + "/data")
    # Public machine-readable coverage makes unverified-country gaps auditable.
    # This is a source directory count, never an actual live tender count.
    with open(OUT + "/data/government-business-sites-coverage.json", "w", encoding="utf-8") as _f:
        json.dump(GOV_SITE_COVERAGE, _f, ensure_ascii=False, indent=2)
    with open(OUT + "/data/enterprise-support-directory.json", "w", encoding="utf-8") as _f:
        json.dump(ENTERPRISE_SUPPORT, _f, ensure_ascii=False, separators=(",",":"))
    with open(OUT + "/data/diplomatic-network-directory.json", "w", encoding="utf-8") as _f:
        json.dump(DIPLOMATIC_NETWORK, _f, ensure_ascii=False, separators=(",",":"))
    # News has its own denominator and never inflates government portal counts.
    with open(OUT + "/data/country-news-coverage.json", "w", encoding="utf-8") as _news_report:
        json.dump(COUNTRY_NEWS_COVERAGE, _news_report, ensure_ascii=False, indent=2)
    with open(OUT + "/data/news-supplemental-sources.json", "w", encoding="utf-8") as _f:
        json.dump({"status":"REFERENCE_LINKS_ONLY","entries":NEWS_SUPPLEMENT}, _f, ensure_ascii=False, indent=2)
    with open(OUT + "/data/industry-source-routes.json", "w", encoding="utf-8") as _f:
        json.dump(INDUSTRY_ROUTES, _f, ensure_ascii=False, separators=(",",":"))
    _industry_feed = os.path.join(ROOT, "data_branch", "feeds", "tenders.json")
    if os.path.isfile(_industry_feed):
        with open(_industry_feed, encoding="utf-8") as _f:
            _industry_tags = _industry_tenders(json.load(_f), INDUSTRY_ROUTES)
    else:
        _industry_tags = {"status":"NO_SOURCE_SNAPSHOT","items":[]}
    with open(OUT + "/data/industry-tender-candidates.json", "w", encoding="utf-8") as _f:
        json.dump(_industry_tags, _f, ensure_ascii=False, separators=(",",":"))
    from news_reference_directory import make as _make_news_directory
    with open(OUT + "/data/news-reference-directory.json", "w", encoding="utf-8") as _f:
        json.dump(_make_news_directory(ROOT), _f, ensure_ascii=False, separators=(",",":"))
    with open(OUT + "/data/environment-weather-emergency-coverage.json", "w", encoding="utf-8") as _f:
        json.dump(EWE_COVERAGE, _f, ensure_ascii=False, indent=2)
    with open(OUT + "/data/environment-weather-emergency-directory.json", "w", encoding="utf-8") as _f:
        json.dump(EWE_SITES, _f, ensure_ascii=False, indent=2)
    for f in ("wmm-logo-white.png", "wmm-logo.png", "gcsme-logo.jpg", "emblem.png", "og.jpg", "spot.jpg", "paper.jpg", "logo-h.webp", "logo-h-lg.webp", "logo-v.webp", "mark.png"): shutil.copy(os.path.join(SRC, f), OUT + "/assets/" + f)
    for f in glob.glob(os.path.join(ROOT, "web", "*")): shutil.copy(f, OUT + "/assets/")
    os.makedirs(OUT + "/embed/gateway", exist_ok=True); shutil.copy(os.path.join(SRC, "gateway.html"), OUT + "/embed/gateway/index.html")
    os.makedirs(OUT + "/assets/fonts", exist_ok=True)
    for fn in ("NEXON Lv1 Gothic OTF Light", "NEXON Lv1 Gothic OTF", "NEXON Lv1 Gothic OTF Bold"):
        dst = OUT + "/assets/fonts/" + fn.replace(" ", "") + ".woff"; loc = os.path.join(SRC, "fonts", fn.replace(" ", "") + ".woff")
        if os.path.exists(loc): shutil.copy(loc, dst); continue
        try:
            import urllib.request, urllib.parse
            urllib.request.urlretrieve("https://fastly.jsdelivr.net/gh/projectnoonnu/noonfonts_20-04@2.1/" + urllib.parse.quote(fn) + ".woff", dst)
        except Exception as ex: print("font download skipped (CDN fallback used):", fn, ex)
    W = lambda p, s: (os.makedirs(os.path.dirname(OUT + p), exist_ok=True), open(OUT + p, "w", encoding="utf8").write(_toc_post(s, p) if p.endswith(".html") else s))
    # Read-only, noindex data quality review utilities from PR #54.
    # Do not add these reviewer-facing pages to the main sitemap or navigation.
    for _review_name in ("quality", "review"):
        _src_review = os.path.join(SRC, "review_pages", _review_name + ".html")
        W("/" + _review_name + "/index.html", open(_src_review, encoding="utf8").read())
    urls = []
    for L in LANGS:
        W(f"/{L}/index.html", home(L)); urls.append((f"/{L}/", {l: f"/{l}/" for l in LANGS}))
        W(f"/{L}/mdb/index.html", mdb_page(L)); urls.append((f"/{L}/mdb/", {l: f"/{l}/mdb/" for l in LANGS}))
        W(f"/{L}/conflict/index.html", conflict_page(L)); urls.append((f"/{L}/conflict/", {l: f"/{l}/conflict/" for l in LANGS}))
        W(f"/{L}/verify/index.html", verify_page(L));
        for _k in P2.LEGAL_ORDER:
            W(f"/{L}/legal/{_k}/index.html", P2.legal_page(L, _k, head, foot, e, LANGS)); urls.append((f"/{L}/legal/{_k}/", {l: f"/{l}/legal/{_k}/" for l in LANGS}))
        W(f"/{L}/consortium/index.html", P2.consortium_page(L, head, foot, e, LANGS)); urls.append((f"/{L}/consortium/", {l: f"/{l}/consortium/" for l in LANGS}))
        W(f"/{L}/consortium/thanks/index.html", P2.thanks_page(L, head, foot, e, LANGS))
        W(f"/{L}/thanks/index.html", P3.thanks2_page(L, C3()))
        W(f"/{L}/member/index.html", P3.member_page(L, C3()))
        W(f"/{L}/how/index.html", P3.how_page(L, C3())); urls.append((f"/{L}/how/", {l: f"/{l}/how/" for l in LANGS}))
        W(f"/{L}/sample/index.html", P3.sample_page(L, C3())); urls.append((f"/{L}/sample/", {l: f"/{l}/sample/" for l in LANGS}))
        W(f"/{L}/unlock/index.html", P3.unlock_page(L, C3())); urls.append((f"/{L}/unlock/", {l: f"/{l}/unlock/" for l in LANGS}))
        W(f"/{L}/gcsme/index.html", P3.gcsme_page(L, C3())); urls.append((f"/{L}/gcsme/", {l: f"/{l}/gcsme/" for l in LANGS}))
        W(f"/{L}/partners/index.html", P3.partners_page(L, C3())); urls.append((f"/{L}/partners/", {l: f"/{l}/partners/" for l in LANGS}))
        W(f"/{L}/individuals/index.html", P3.individuals_page(L, C3())); urls.append((f"/{L}/individuals/", {l: f"/{l}/individuals/" for l in LANGS}))
        W(f"/{L}/notices/index.html", P3.notices_page(L, C3())); urls.append((f"/{L}/notices/", {l: f"/{l}/notices/" for l in LANGS}))
        W(f"/{L}/solutions/index.html", P3.solutions_page(L, C3())); urls.append((f"/{L}/solutions/", {l: f"/{l}/solutions/" for l in LANGS}))
        W(f"/{L}/win/index.html", WIN.win_page(L, C3())); urls.append((f"/{L}/win/", {l: f"/{l}/win/" for l in LANGS}))
        W(f"/{L}/membership/index.html", P3.membership_page(L, C3())); urls.append((f"/{L}/membership/", {l: f"/{l}/membership/" for l in LANGS}))
        W(f"/{L}/pricing/index.html", P3.pricing_page(L, C3(), PLANS, PLAN_NOTE)); urls.append((f"/{L}/pricing/", {l: f"/{l}/pricing/" for l in LANGS}))
        W(f"/{L}/projects/index.html", P2.projects_page(L, head, foot, e, LANGS, flag, vbh)); urls.append((f"/{L}/projects/", {l: f"/{l}/projects/" for l in LANGS}))
        W(f"/{L}/experts/index.html", P2.experts_page(L, head, foot, e, LANGS)); urls.append((f"/{L}/experts/", {l: f"/{l}/experts/" for l in LANGS}))
        # ON HOLD (2026-10-31): talent-demand page kept in pages2.talent_page; re-enable when the owner says so
        # W(f"/{L}/talent/index.html", P2.talent_page(L, head, foot, e, LANGS)); urls.append((f"/{L}/talent/", {l: f"/{l}/talent/" for l in LANGS}))
        W(f"/{L}/contracts/index.html", P2.contracts_page(L, head, foot, e, LANGS)); urls.append((f"/{L}/contracts/", {l: f"/{l}/contracts/" for l in LANGS}))
        urls.append((f"/{L}/verify/", {l: f"/{l}/verify/" for l in LANGS}))
        for _g in GUIDES:
            if _g in BY:
                W(f"/{L}/{BY[_g]['slug']}/guide/index.html", guide_page(_g, L)); urls.append((f"{url(L,_g)}guide/", {l: f"{url(l,_g)}guide/" for l in LANGS}))
        W(f"/{L}/about/index.html", ABOUT.page(L, dict(C3(), img=P3.img, credit=P3.credit, paylink=P3.paylink, ld=ld, ORG=ORG))); urls.append((f"/{L}/about/", {l: f"/{l}/about/" for l in LANGS}))
        W(f"/{L}/prepare/index.html", stock_page(L)); urls.append((f"/{L}/prepare/", {l: f"/{l}/prepare/" for l in LANGS}))
        W(f"/{L}/ready/index.html", ready_page(L)); urls.append((f"/{L}/ready/", {l: f"/{l}/ready/" for l in LANGS}))
        # Isolated review-only self-reliance module. Preserve legacy /ready/ and /prepare/.
        # Intentionally absent from sitemap/navigation until signed-off product/data review.
        _rs = os.path.join(SRC, "resilience_pages", L + ".html")
        W(f"/{L}/resilience/index.html", open(_rs, encoding="utf8").read())
        W(f"/{L}/feeds/index.html", feeds_page(L)); W(f"/{L}/embed/index.html", embed_page(L)); W(f"/{L}/account/index.html", account_page(L)); import pages_req as PRQ; W(f"/{L}/request/index.html", PRQ.request_page(L, head, foot, LANGS)); urls.append((f"/{L}/request/", {l: f"/{l}/request/" for l in LANGS}))
        for c in META:
            W(f"/{L}/{c['slug']}/index.html", country_page(c["iso"], L))
            urls.append((url(L, c["iso"]), {l: url(l, c["iso"]) for l in LANGS}))
        for x in REGS:
            W(f"/{L}/{BY[x['iso']]['slug']}/index.html", country_page(x["iso"], L))
            urls.append((url(L, x["iso"]), {l: url(l, x["iso"]) for l in LANGS}))
    for L in ("ko", "en"):
        W(f"/feeds/{L}/all.xml", rss(L))
        for k in INDUSTRIES: W(f"/feeds/{L}/{k}.xml", rss(L, k))
    # data for map, search, widget
    cj = [{"iso": c["iso"], "slug": c["slug"], "r": c["r"], "done": done(c["iso"]), "risk": lvl(c["iso"]), "names": NAMES[c["iso"]]} for c in META]
    W("/data/countries.json", json.dumps(cj, ensure_ascii=False))
    W("/data/regions.json", json.dumps([{"code": x["iso"], "parent": x["parent"], "type": x["type"], "slug": BY[x["iso"]]["slug"], "done": done(x["iso"]), "ko": x["ko"], "en": x["en"]} for x in REGS], ensure_ascii=False))
    # Separate sovereign and subnational read-only directories, not mixed in coverage totals.
    for _source_file in ("territory_official_sources.json", "country_defence_official_sources.json"):
        W("/data/" + _source_file, open(os.path.join(SRC, _source_file), encoding="utf8").read())
    # Curated-source coverage is independent of live alerts and procurement/news counts.
    _region_counts = {}
    for _code, _record in TERRITORY_SOURCE_SITES.items():
        _counts = {k: len(_record.get(k) or []) for k in (
            "government_business", "news_media", "environment", "meteorology",
            "emergency", "defence_security", "public_health", "critical_infrastructure")}
        _region_counts[_code] = {"name_en": _record["name_en"], "parent_iso": _record["parent_iso"],
            "counts": _counts, "government_three_recorded": _counts["government_business"] >= 3,
            "news_three_recorded": _counts["news_media"] >= 3, "live_verified": False}
    W("/data/territory-source-coverage.json", json.dumps({
        "regions_total": len(_region_counts),
        "regions_with_three_government_sources_recorded": sum(x["government_three_recorded"] for x in _region_counts.values()),
        "regions_with_three_news_sources_recorded": sum(x["news_three_recorded"] for x in _region_counts.values()),
        "not_live_verified": True, "regions": _region_counts}, ensure_ascii=False))
    _defence_counts = {iso: len(item["official_sites"]) for iso, item in NATIONAL_DEFENCE_SITES.items()}
    W("/data/country-defence-coverage.json", json.dumps({
        "countries_total": len(_defence_counts), "target_official_links": len(_defence_counts) * 3,
        "registered_official_links": sum(_defence_counts.values()),
        "countries_with_three_recorded": sum(n >= 3 for n in _defence_counts.values()),
        "countries_with_three_not_classified_no_standing_army": sum(
            len(item["official_sites"]) >= 3 and item.get("defence_structure") not in ("no_standing_army", "no_regular_armed_forces")
            for item in NATIONAL_DEFENCE_SITES.values()),
        "countries_no_standing_army": [iso for iso, item in NATIONAL_DEFENCE_SITES.items()
            if item.get("defence_structure") in ("no_standing_army", "no_regular_armed_forces")],
        "registered_links_in_no_standing_army_countries": sum(
            len(item["official_sites"]) for item in NATIONAL_DEFENCE_SITES.values()
            if item.get("defence_structure") in ("no_standing_army", "no_regular_armed_forces")),
        "remaining_minimum_slots": sum(max(0, 3 - n) for n in _defence_counts.values()),
        "applicability_note": "Three separate military institutions cannot exist in every sovereign state. Entries for countries without standing armies are civilian security / policy links, not military branches.",
        "not_live_verified": True, "country_counts": _defence_counts}, ensure_ascii=False))
    # Stage documentary, unverified country food profiles independently of tender/region data.
    # Official preparedness references are NOT product or shelf-life certification.
    for _rs_file in ("wmm-food-country-profiles.json", "wmm-food-primary-guidance-reviewed.json"):
        _rs_path = os.path.join(SRC, _rs_file)
        W("/data/" + _rs_file, open(_rs_path, encoding="utf8").read())
    hz = os.path.join(ROOT, "export", "hazards.json")
    W("/data/hazards.json", open(hz, encoding="utf8").read() if os.path.exists(hz) else "{}")
    W("/assets/gvhdr.js", _gvhdr_js(NAV, LANG_NAME, LANG_SHORT, AT, MENU))
    oi = []
    for iso, d in DATA.items():
        if not done(iso): continue
        en = d.get("en") or {}
        for kind, arr, arr_en in (("biz", d.get("biz"), en.get("biz")), ("tenders", d.get("tenders"), en.get("tenders")), ("oda", d.get("oda"), en.get("oda"))):
            for i, x in enumerate(arr or []):
                if not isinstance(x, dict): continue
                xe = arr_en[i] if isinstance(arr_en, list) and i < len(arr_en) and isinstance(arr_en[i], dict) else {}
                txt = (json.dumps(x, ensure_ascii=False) + json.dumps(xe, ensure_ascii=False)).lower()
                ind = [k for k, v in INDUSTRIES.items() if any(w.lower() in txt for w in v[2])]
                oi.append({"iso": iso, "slug": BY[iso]["slug"], "kind": kind, "ko": x.get("title"), "en": xe.get("title") or x.get("title"), "deadline": x.get("deadline", ""), "ind": ind, "names": NAMES[iso], "u": d.get("updated", ""), "source_review_status": "individual_notice_unverified", "official_notice_verified": False, "may_send_business_alert": False, "is_live_tender": False})
    oi.sort(key=lambda x: x["u"], reverse=True)
    W("/data/opps.json", json.dumps({"updated": TODAY, "index_kind": "unverified_country_brief_candidates", "verified_official_notice_count": 0, "automated_customer_alerts_allowed": False, "source_evidence_policy": "Individual official notice URL + current publication deadline must be independently reviewed before publication as a tender", "items": oi}, ensure_ascii=False))
    for iso, d in DATA.items():
        if done(iso):
            def _strip(o):
                if isinstance(o, dict): return {k: _strip(v) for k, v in o.items() if k not in ("why", "target", "basis", "fit", "history", "guide")}
                if isinstance(o, list): return [_strip(v) for v in o]
                return o
            c = _strip(d)
            _subs = [c] + [v for v in ([c.get("en")] + list((c.get("i18n") or {}).values())) if isinstance(v, dict)]
            for _x in _subs:
                if isinstance(_x.get("tenders"), list): _x["tenders"] = sorted(_x["tenders"], key=_open_first)
                for _k, _n in (("agenda", 3), ("projects", 2), ("tenders", 2), ("oda", 2), ("krwins", 2), ("krsupport", 2)):
                    if isinstance(_x.get(_k), list): _x[_k] = _x[_k][:_n]
                if isinstance(_x.get("gov"), dict) and isinstance(_x["gov"].get("notices"), list): _x["gov"]["notices"] = _x["gov"]["notices"][:2]
            W(f"/data/c/{iso}.json", json.dumps({"iso": iso, "name": BY[iso]["en"], **c}, ensure_ascii=False))
    # member-only analysis (why-now, target buyers, basis) -> private/m/<L>/<ISO>.json, encrypted later by tools/member.py
    _pm = os.path.join(ROOT, "private", "m")
    for _L in LANGS:
        os.makedirs(os.path.join(_pm, _L), exist_ok=True)
        for iso, d in DATA.items():
            if not done(iso): continue
            _b = [x if isinstance(x, dict) else {"title": x} for x in (G(d, "biz", _L) or [])]
            _o = {"iso": iso, "biz": [{k: x.get(k) for k in ("title", "why", "target", "basis") if x.get(k)} for x in _b]}
            if (_L, iso) in MORE: _o["more"] = MORE[(_L, iso)]
            if any(len(x) > 1 for x in _o["biz"]) or "more" in _o:
                with open(os.path.join(_pm, _L, iso + ".json"), "w", encoding="utf8") as _f: json.dump(_o, _f, ensure_ascii=False)
        if (_L, "_home") in MORE:
            with open(os.path.join(_pm, _L, "_home.json"), "w", encoding="utf8") as _f: json.dump({"more": MORE[(_L, "_home")]}, _f, ensure_ascii=False)
    # Standalone local FAQ: zero backend, 7 language options, no member gate or customer POST.
    with open(os.path.join(SRC, "customer-support.html"), encoding="utf8") as _support:
        W("/support/index.html", _support.read())
    W("/widget/index.html", widget()); W("/embed.js", embed_js())
    # root: language pick
    W("/index.html", f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>GOV RADAR — 193 governments</title>
<meta name="description" content="{e(T['en']['desc_home'])}"><link rel="canonical" href="{BASE}/en/">{''.join(f'<link rel="alternate" hreflang="{l}" href="{BASE}/{l}/">' for l in LANGS)}<link rel="alternate" hreflang="x-default" href="{BASE}/en/">
<meta property="og:image" content="{BASE}/assets/og.jpg"><link rel="icon" href="/assets/mark.png">
<script>var n=(navigator.language||"en").slice(0,2).toLowerCase(),L={json.dumps(LANGS)},l=L.indexOf(n)>=0?n:"en",h=location.hash,m=0;if(/access_token|confirmation_token|recovery_token|invite_token|error=/.test(h))m=1;location.replace(m?"/"+l+"/"+h:(l==="ko"?"/map/":"/map/"+l+"/"));</script>
<style>body{{background:#0a0a0a;color:#f2f2ef;font-family:system-ui;display:grid;place-items:center;min-height:100vh;margin:0}}a{{color:#f2f2ef;margin:0 8px}}</style></head>
<body><div><h1>GOV RADAR</h1>{''.join(f'<a href="/{l}/">{LANG_NAME[l]}</a>' for l in LANGS)}</div></body></html>""")
    W("/404.html", home("en").replace("<title>", "<title>404 · ", 1))
    # sitemap (with hreflang), robots, llms.txt, headers
    sm = ['<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for p, alts in urls:
        iso = next((k for k, c in BY.items() if p.endswith("/" + c["slug"] + "/")), None)
        lm = (DATA.get(iso) or {}).get("updated", TODAY) if iso else TODAY
        sm.append(f"<url><loc>{BASE}{p}</loc><lastmod>{lm}</lastmod>" + "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{BASE}{a}"/>' for l, a in alts.items()) + "</url>")
    sm.append("</urlset>"); W("/sitemap.xml", "".join(sm))
    W("/_redirects", "".join(f"/{p}  /ko/{p}/  301\n/{p}/  /ko/{p}/  301\n" for p in ["about","conflict","verify","prepare","ready","mdb","feeds","embed","account","consortium","projects","contracts","experts","solutions","pricing","notices","individuals","unlock","gcsme","partners","request"]))
    try:
        from PIL import Image
        im = Image.open(os.path.join(OUT, "assets", "mark.png")).convert("RGBA"); im.save(os.path.join(OUT, "favicon.ico"), sizes=[(16,16),(32,32),(48,48)])
    except Exception as ex: print("favicon skipped", ex)
    W("/robots.txt", f"User-agent: *\nAllow: /\nDisallow: /widget/\n\nSitemap: {BASE}/sitemap.xml\n")
    llms = [f"# GOV RADAR (WMM × GCSME)", "", f"> {T['en']['desc_home']}", "", "Publisher: WORLD MAKING MEMBERS Co., Ltd. (Seoul) with Global & Commonwealth SME Club (London). Contact leedukyoung74@gmail.com", "", "## Countries (English)"]
    llms += [f"- [{c['en']}]({BASE}{url('en', c['iso'])}): {((DATA.get(c['iso']) or {}).get('en') or {}).get('summary', '')[:160]}" for c in META if done(c["iso"])]
    llms += ["", "## Autonomous & special regions"] + [f"- [{x['en']}]({BASE}{url('en', x['iso'])}) — {BY[x['parent']]['en']}: {((DATA.get(x['iso']) or {}).get('en') or {}).get('summary', '')[:160]}" for x in REGS]
    llms += ["", "## 국가 (한국어)"] + [f"- [{c['ko']}]({BASE}{url('ko', c['iso'])})" for c in META if done(c["iso"])]
    W("/llms.txt", "\n".join(llms) + "\n")
    W("/_headers", "/assets/*\n  Cache-Control: public, max-age=604800\n/data/*\n  Cache-Control: public, max-age=3600\n  X-Robots-Tag: noindex\n/widget/*\n  Content-Security-Policy: frame-ancestors *\n/embed/*\n  Content-Security-Policy: frame-ancestors *\n/*\n  X-Content-Type-Options: nosniff\n")
    # Non-Korean pages: replace stray Korean words left inside English data with English
    _K2E = [("조달정책위원회", "Government Procurement Policy Board"), ("국민재난안전포털", "Korea Safety Portal"), ("기상청", "Korea Meteorological Administration"),
            ("연방 조달 포털, SICAF 포함", "federal procurement portal, incl. SICAF"), ("국가조달청", "national procurement agency"), ("중소기업청", "SME agency"),
            ("전자입찰", "e-bidding"), ("무상", "grant"), ("승인", "approved"), ("진행", "ongoing"), ("발굴", "identified")]
    def _k2e(m):
        t = m.group(1)
        if not re.search(r"[가-힣]", t): return m.group(0)
        for k, v in _K2E: t = t.replace(k, v)
        return ">" + t + "<"
    for _L in [l for l in LANGS if l != "ko"]:
        for dp, _, fs in os.walk(os.path.join(OUT, _L)):
            for fn in fs:
                if not fn.endswith(".html"): continue
                fp = os.path.join(dp, fn); h = open(fp, encoding="utf-8").read()
                if not re.search(r"[가-힣]", h): continue
                parts = re.split(r"(<script\b.*?</script>|<style\b.*?</style>)", h, flags=re.S)
                for i in range(0, len(parts), 2): parts[i] = re.sub(r">([^<>]+)<", _k2e, parts[i])
                h2 = "".join(parts)
                if h2 != h: open(fp, "w", encoding="utf-8").write(h2)
    # UI strings for es/fr/ar/vi/id: exact text-node replacement from English (src/i18n_ui/<L>_*.json)
    import html as _h
    _NUMPAT = re.compile(r"(\d+) tenders · (\d+) government projects · (\d+) countries")
    _NUMTR = {"es": "{0} licitaciones · {1} proyectos públicos · {2} países", "fr": "{0} appels d'offres · {1} projets publics · {2} pays",
              "ar": "{0} مناقصة · {1} مشروعًا حكوميًا · {2} دولة", "vi": "{0} gói thầu · {1} dự án chính phủ · {2} quốc gia", "id": "{0} tender · {1} proyek pemerintah · {2} negara"}
    for _L in ("es", "fr", "ar", "vi", "id"):
        mp = {}
        for f in sorted(glob.glob(os.path.join(SRC, "i18n_ui", _L + "_u*.json"))):
            try: mp.update({k: v for k, v in json.load(open(f, encoding="utf8")).items() if isinstance(v, str) and v.strip()})
            except Exception: pass
        if not mp: continue
        def _tn(m):
            raw = m.group(1); s = _h.unescape(raw).strip()
            v = mp.get(s)
            if not v:
                mm = _NUMPAT.fullmatch(s)
                if mm: v = _NUMTR[_L].format(*mm.groups())
            if not v: return m.group(0)
            lead = raw[:len(raw) - len(raw.lstrip())]; tail = raw[len(raw.rstrip()):]
            return ">" + lead + _h.escape(v, quote=False) + tail + "<"
        def _at(m):
            s = _h.unescape(m.group(2)).strip(); v = mp.get(s)
            return f'{m.group(1)}="{_h.escape(v)}"' if v else m.group(0)
        for dp, _, fs in os.walk(os.path.join(OUT, _L)):
            for fn in fs:
                if not fn.endswith(".html"): continue
                fp = os.path.join(dp, fn); h = open(fp, encoding="utf-8").read()
                parts = re.split(r"(<script\b.*?</script>|<style\b.*?</style>)", h, flags=re.S)
                for i in range(0, len(parts), 2):
                    parts[i] = re.sub(r">([^<>]+)<", _tn, parts[i])
                    parts[i] = re.sub(r'\b(placeholder|aria-label|title)="([^"]+)"', _at, parts[i])
                h2 = "".join(parts)
                if h2 != h: open(fp, "w", encoding="utf-8").write(h2)
    # cache-busting: /assets/* is cached 7 days, so stamp CSS/JS links with a content hash
    import hashlib
    ver = {}
    _sc = os.path.join(OUT, "assets", "site.css")
    if os.path.exists(_sc) and "nav-renew" not in open(_sc, encoding="utf-8").read():
        open(_sc, "a", encoding="utf-8").write(_NAVCSS + _SITECSS)
    for f in ["site.css", "site.js", "hotmap.js", "auth.js", "config.js"]:
        fp = os.path.join(OUT, "assets", f)
        if os.path.exists(fp): ver[f] = hashlib.md5(open(fp, "rb").read()).hexdigest()[:8]
    for dp, _, fs in os.walk(OUT):
        for fn in fs:
            if not fn.endswith(".html"): continue
            fp = os.path.join(dp, fn); h = open(fp, encoding="utf-8").read(); h2 = h
            for f, v in ver.items(): h2 = h2.replace(f'/assets/{f}"', f'/assets/{f}?v={v}"')
            if h2 != h: open(fp, "w", encoding="utf-8").write(h2)
    n = sum(len(fs) for _, _, fs in os.walk(OUT))
    print(f"built {n} files · {sum(done(i) for i in BY if not is_reg(i))} researched countries · {sum(done(x["iso"]) for x in REGS)} regions · {len(oi)} opportunities · base {BASE}")

if __name__ == "__main__": build()
