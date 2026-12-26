# Second menu bar (always directly under the top bar) + shared header for the stand-alone pages (/hazards/, /signals/).
import json, html as _h

def _e(s): return _h.escape(str(s), quote=True)

LBL = {
 "map":       {"ko":"세계 지도","en":"World map","es":"Mapa mundial","fr":"Carte du monde","ar":"خريطة العالم","vi":"Bản đồ thế giới","id":"Peta dunia"},
 "list":      {"ko":"전체 국가","en":"All countries","es":"Todos los países","fr":"Tous les pays","ar":"كل الدول","vi":"Tất cả quốc gia","id":"Semua negara"},
 "mdb":       {"ko":"입찰·사업","en":"Tenders","es":"Licitaciones","fr":"Appels d'offres","ar":"المناقصات","vi":"Đấu thầu","id":"Tender"},
 "projects":  {"ko":"프로젝트 랩","en":"Project lab","es":"Laboratorio de proyectos","fr":"Labo projets","ar":"مختبر المشاريع","vi":"Xưởng dự án","id":"Lab proyek"},
 "consortium":{"ko":"컨소시엄","en":"Consortium","es":"Consorcio","fr":"Consortium","ar":"الكونسورتيوم","vi":"Liên danh","id":"Konsorsium"},
 "experts":   {"ko":"전문가 참여","en":"Experts","es":"Expertos","fr":"Experts","ar":"الخبراء","vi":"Chuyên gia","id":"Pakar"},
 "partners":  {"ko":"협력 참여","en":"Partners","es":"Socios","fr":"Partenaires","ar":"الشركاء","vi":"Đối tác","id":"Mitra"},
 "win":       {"ko":"수주 센터","en":"Win centre","es":"Centro para ganar","fr":"Centre pour gagner","ar":"مركز الفوز بالعقود","vi":"Trung tâm trúng thầu","id":"Pusat menang tender"},
 "notices":   {"ko":"공지","en":"Notices","es":"Avisos","fr":"Annonces","ar":"إعلانات","vi":"Thông báo","id":"Pengumuman"},
 "solutions": {"ko":"진출 지원","en":"Go global","es":"Expansión","fr":"S'implanter","ar":"التوسع الدولي","vi":"Ra quốc tế","id":"Ekspansi global"},
 "gcsme":     {"ko":"GCSME","en":"GCSME","es":"GCSME","fr":"GCSME","ar":"GCSME","vi":"GCSME","id":"GCSME"},
 "request":   {"ko":"분석 의뢰","en":"Request analysis","es":"Solicitar análisis","fr":"Demander une analyse","ar":"طلب تحليل","vi":"Yêu cầu phân tích","id":"Minta analisis"},
 "sample":    {"ko":"결과물 샘플","en":"Samples","es":"Ejemplos","fr":"Exemples","ar":"نماذج","vi":"Mẫu","id":"Contoh"},
 "contracts": {"ko":"계약서","en":"Contracts","es":"Contratos","fr":"Contrats","ar":"العقود","vi":"Hợp đồng","id":"Kontrak"},
 "live":      {"ko":"실시간 상황판","en":"Live board","es":"Panel en vivo","fr":"Tableau en direct","ar":"اللوحة المباشرة","vi":"Bảng trực tiếp","id":"Papan langsung"},
 "conflict":  {"ko":"세계 상황","en":"World watch","es":"Situación mundial","fr":"Veille mondiale","ar":"الوضع العالمي","vi":"Tình hình","id":"Situasi dunia"},
 "hazards":   {"ko":"재난 지도","en":"Hazard map","es":"Mapa de riesgos","fr":"Carte des risques","ar":"خريطة المخاطر","vi":"Bản đồ thảm họa","id":"Peta bahaya"},
 "cyber":     {"ko":"사이버 공격","en":"Cyberattacks","es":"Ciberataques","fr":"Cyberattaques","ar":"الهجمات السيبرانية","vi":"Tấn công mạng","id":"Serangan siber"},
 "alerts":    {"ko":"각국 대비 권고","en":"Government advice","es":"Avisos de gobiernos","fr":"Consignes des États","ar":"توصيات الحكومات","vi":"Khuyến cáo các nước","id":"Imbauan pemerintah"},
 "ready":     {"ko":"재난 대비","en":"Preparedness","es":"Preparación","fr":"Préparation","ar":"الاستعداد","vi":"Phòng chống thiên tai","id":"Kesiapsiagaan"},
 "prepare":   {"ko":"비축 키트","en":"Stockpile kit","es":"Kit de reservas","fr":"Kit de réserves","ar":"حقيبة الطوارئ","vi":"Túi dự phòng khẩn cấp","id":"Kit persediaan"},
 "signals":   {"ko":"7인 전망·표지 풍자","en":"Seven outlooks & covers","es":"Siete perspectivas y portadas","fr":"Sept perspectives et couvertures","ar":"سبع رؤى والأغلفة","vi":"Bảy dự báo & bìa báo","id":"Tujuh pandangan & sampul"},
 "act":       {"ko":"대응 솔루션","en":"Practical response","es":"Respuesta práctica","fr":"Réponse pratique","ar":"الاستجابة العملية","vi":"Ứng phó thực tế","id":"Respons praktis"},
 "pricing":   {"ko":"요금·회원","en":"Pricing","es":"Precios","fr":"Tarifs","ar":"الأسعار","vi":"Bảng giá","id":"Harga"},
 "member":    {"ko":"회원 자료","en":"Member area","es":"Área de socios","fr":"Espace membre","ar":"منطقة الأعضاء","vi":"Khu thành viên","id":"Area anggota"},
 "account":   {"ko":"내 계정","en":"My account","es":"Mi cuenta","fr":"Mon compte","ar":"حسابي","vi":"Tài khoản","id":"Akun saya"},
 "about":     {"ko":"회사 소개","en":"About","es":"Acerca de","fr":"À propos","ar":"من نحن","vi":"Giới thiệu","id":"Tentang"},
 "legal":     {"ko":"약관·정책","en":"Terms & policy","es":"Términos","fr":"Conditions","ar":"الشروط","vi":"Điều khoản","id":"Ketentuan"},
}
GROUPS = {
 "map":    ["map", "list", "sample", "request", "notices"],
 "biz":    ["mdb", "win", "projects", "consortium", "experts", "partners", "notices"],
 "go":     ["solutions", "gcsme", "request", "sample", "contracts"],
 "world":  ["live", "conflict", "hazards", "cyber", "alerts", "ready", "prepare", "signals", "act"],
 "member": ["pricing", "member", "account", "request", "about", "legal"],
}
SEG2G = {"mdb":"biz","win":"biz","projects":"biz","consortium":"biz","experts":"biz","partners":"biz","notices":"biz",
         "solutions":"go","gcsme":"go","request":"go","sample":"go","contracts":"go",
         "conflict":"world","ready":"world","prepare":"world",
         "pricing":"member","member":"member","account":"member","about":"member","legal":"member"}

def href(L, k):
    if k == "map": return f"/{L}/#map"
    if k == "list": return f"/{L}/#gwrap"
    if k == "hazards": return "/hazards/" if L == "ko" else f"/hazards/?l={L}"
    if k == "signals": return "/signals/" if L == "ko" else "/signals/en/"
    if k == "act": return "/signals/#act" if L == "ko" else "/signals/en/#act"
    if k == "cyber": return "/cyber/" if L == "ko" else f"/cyber/{L}/"
    if k == "live": return "/live/" if L == "ko" else f"/live/{L}/"
    if k == "alerts": return "/alerts/" if L == "ko" else f"/alerts/{L}/"
    if k == "legal": return f"/{L}/legal/terms/"
    return f"/{L}/{k}/"

def items(L, g):
    return [(k, href(L, k), LBL[k][L]) for k in GROUPS[g] if LBL[k].get(L)]

def group_of(path):
    seg = (path.strip("/").split("/") + ["", ""])[1]
    return SEG2G.get(seg, "map"), seg

def subnav(L, path, group=None, active=None):
    g, seg = group_of(path)
    g = group or g; act = active or (seg if seg in LBL else ("map" if g == "map" else ""))
    a = "".join(f'<a href="{_e(h)}"{" aria-current=\"page\"" if k == act else ""}>{_e(t)}</a>' for k, h, t in items(L, g))
    return f'<nav class="subnav" aria-label="sub"><div class="in">{a}</div></nav>'

# ---- 2026-11-22 개편: 상단 메뉴 5개 + 펼침 목록 + '솔루션 요청' 버튼 (정적 페이지와 gvhdr.js 공용) ----
P2G = {"#map": "map", "mdb/": "biz", "solutions/": "go", "conflict/": "world", "pricing/": "member"}
CTA = {"ko":"솔루션 요청","en":"Request solutions","es":"Solicitar soluciones","fr":"Demander des solutions","ar":"طلب الحلول","vi":"Yêu cầu giải pháp","id":"Minta solusi"}

def cta_href(L):
    return f"/{L}/?stay=1#solutions"

def navgroups(L, NAV, cur_group=None):
    out = []
    for p, lbl in NAV[L]:
        g = P2G.get(p, "map")
        top = href(L, "live") if g == "world" else f"/{L}/{p}"
        sub = "".join(f'<a href="{_e(h)}">{_e(t)}</a>' for k, h, t in items(L, g) if h != top)
        cur = ' aria-current="page"' if g == cur_group else ""
        out.append(f'<div class="nvg"><a href="{_e(top)}"{cur}>{_e(lbl)}</a><div class="nvd">{sub}</div></div>')
    return "".join(out)

SITECSS = """small{overflow-wrap:anywhere}
/* site-light 2026-11-22: 흰 바탕 통일 */
body{background:#fff!important;background-image:none!important}
body::before{display:none!important}
.prepbar{background:#F5F6F8!important;color:#0B1526!important;border-bottom:1px solid #E3E7ED}
.prepbar b{color:#C7362E!important}
.pchips button{border-color:#D5DAE1!important;color:#4A5568!important;background:#fff!important}
.pchips button.on,.prepbar .pkit{background:#0B1526!important;color:#fff!important;border-color:#0B1526!important}
.chero:not(.img-cons):not(.img-proj):not(.img-cf){background:#F5F6F8!important;color:#0B1526!important;border-bottom:1px solid #E3E7ED}
.chero:not(.img-cons):not(.img-proj):not(.img-cf) :is(.alt,.meta,.crumb,.crumb a,.lede){color:#4A5568!important}
.chero:not(.img-cons):not(.img-proj):not(.img-cf) a{color:#0B1526}
.chero:not(.img-cons):not(.img-proj):not(.img-cf) .badge,.chero:not(.img-cons):not(.img-proj):not(.img-cf) [class*=lvl]{border-color:#0B1526}
"""

NAVCSS = """
/* nav-renew 2026-11-22 */
.nvg{position:relative;display:flex;align-items:center}
.nvd{display:none;position:absolute;top:100%;left:0;z-index:80;min-width:210px;padding:8px;background:#fff;border:1px solid #E3E7ED;border-radius:12px;box-shadow:0 16px 40px rgba(11,21,38,.14);flex-direction:column}
[dir=rtl] .nvd{left:auto;right:0}
.nvd a{display:block;white-space:nowrap;font-size:14px!important;padding:9px 12px!important;color:#0B1526!important;border-radius:8px!important;border:0!important;text-decoration:none;background:transparent!important}
.nvd a:hover{background:#F5F6F8!important}
.nvg:hover>.nvd,.nvg:focus-within>.nvd{display:flex}
.navcta{display:inline-flex;align-items:center;white-space:nowrap;background:#0B1526;color:#fff!important;border-radius:999px;padding:8px 16px;font-weight:700;font-size:13.5px;text-decoration:none}
.navcta:hover{background:#1d2b44}
@media (max-width:1020px){.nvg{flex-direction:column;align-items:stretch}.nvd{display:flex;position:static;box-shadow:none;border:0;padding:0 0 8px 14px;min-width:0;background:transparent}[dir=rtl] .nvd{padding:0 14px 8px 0}.nvd a{font-size:14.5px!important;padding:8px 6px!important;color:#4A5568!important}.navcta{display:none}}
.nav,.gvh .gtop{background:#fff!important}
.subnav{background:#fff!important;border-bottom:1px solid #E3E7ED!important}
.subnav .in{flex-wrap:nowrap!important;overflow-x:auto;scrollbar-width:none}
.subnav a{color:#4A5568!important;background:transparent!important}
.subnav a:hover{background:#F5F6F8!important;color:#0B1526!important}
.subnav a[aria-current]{background:#0B1526!important;color:#fff!important}
.nav.compact .nvg{flex-direction:column;align-items:stretch}.nav.compact .nvd{display:flex;position:static;box-shadow:none;border:0;padding:0 0 8px 14px;background:transparent}
"""

def gvhdr_js(NAV, LANG_NAME, LANG_SHORT, AT, MENU):
    data = {"nav": {}, "sub": {}, "lang": LANG_NAME, "short": LANG_SHORT,
            "login": {L: AT[L]["login"] for L in LANG_NAME}, "menu": MENU, "cta": CTA}
    for L in LANG_NAME:
        data["nav"][L] = [[("/hazards/" if L == "ko" else f"/hazards/?l={L}") if p == "@hazards" else ("/signals/" if L == "ko" else "/signals/en/") if p == "@signals" else ("/cyber/" if L == "ko" else f"/cyber/{L}/") if p == "@cyber" else (href(L, "live") if P2G.get(p) == "world" else f"/{L}/{p}"), lbl, P2G.get(p, "map")] for p, lbl in NAV[L]]
        data["sub"][L] = {g: [[k, h, t] for k, h, t in items(L, g)] for g in GROUPS}
    css = r"""
.gvh,.gvh *{box-sizing:border-box}
.gvh{--gb:#F5F5F2;--gp:#fff;--gi:#0B0B0B;--gm:#5C5C5A;--gl:#D7D7D3;position:sticky;top:0;z-index:60;font:400 15px/1.5 "WMM Nexon","NEXON Lv1 Gothic OTF","Apple SD Gothic Neo","Malgun Gothic",sans-serif;color:var(--gi)}
@media (prefers-color-scheme:dark){.gvh{--gb:#0A0A0A;--gp:#141414;--gi:#F2F2EF;--gm:#9A9A96;--gl:#2B2B2A}}
.gvh .gin{max-width:1200px;margin:0 auto;padding:0 max(16px,env(safe-area-inset-left))}
.gvh .gtop{background:var(--gb);border-bottom:1px solid var(--gl)}
.gvh .gtop .gin{display:flex;align-items:center;gap:14px;height:60px}
.gvh .gbrand{flex:0 0 auto;display:flex}.gvh .gbrand img{height:40px;width:120px;object-fit:contain;display:block}
.gvh .glinks{flex:1 1 auto;display:flex;justify-content:center;min-width:0}
.gvh .glinks a{white-space:nowrap;font-size:14px;padding:8px 11px;color:var(--gm);text-decoration:none;border-radius:6px}
.gvh .glinks a:hover,.gvh .glinks a[aria-current]{color:var(--gi);background:color-mix(in srgb,var(--gi) 7%,transparent)}
.gvh .gr{display:flex;align-items:center;gap:8px;flex:0 0 auto}
.gvh select{font:inherit;font-size:13px;padding:6px 8px;border:1px solid var(--gl);border-radius:6px;background:var(--gp);color:var(--gi);max-width:132px}
.gvh .glog{display:inline-flex;align-items:center;border:1px solid var(--gi);background:var(--gp);color:var(--gi);border-radius:8px;padding:6px 12px;font-family:inherit;font-weight:700;font-size:13px;text-decoration:none;white-space:nowrap}
.gvh .gbur{display:none;width:40px;height:40px;border:1px solid var(--gl);border-radius:8px;background:var(--gp);padding:10px 9px;flex-direction:column;justify-content:space-between;cursor:pointer}
.gvh .gbur span{display:block;height:2px;background:var(--gi);border-radius:2px}
.gvh .subnav{background:#0b0b0b;border-bottom:1px solid #2a2a28}
@media (max-width:1240px){.gvh .glinks a{padding:8px 6px;font-size:13px}}
@media (max-width:1020px){.gvh .glinks{display:none;position:fixed;top:60px;left:0;right:0;flex-direction:column;background:var(--gb);border-bottom:1px solid var(--gl);padding:8px 16px 16px;box-shadow:0 18px 30px rgba(0,0,0,.18)}
 .gvh .glinks.open{display:flex}.gvh .glinks a{font-size:16px;padding:13px 6px;border-bottom:1px solid var(--gl);border-radius:0;color:var(--gi)}
 .gvh .gbur{display:flex}.gvh select{max-width:96px}.gvh .gr{margin-left:auto}}
@media (max-width:480px){.gvh .gtop .gin{gap:8px}.gvh .gbrand img{width:92px;height:34px}.gvh select{max-width:78px;padding:6px 4px}.gvh .glog{padding:6px 8px;font-size:12px}.gvh .gr{gap:6px}}
@media (max-width:400px){.gvh .gtop .gin{gap:6px;padding:0 10px}.gvh .gbrand img{width:76px;height:30px}.gvh select{max-width:64px;font-size:12px}.gvh .glog{padding:5px 7px;font-size:11.5px}.gvh .gbur{width:36px;height:36px;padding:9px 8px}.gvh .gr{gap:5px;min-width:0}}
"""
    js = r"""(function(){var D=__DATA__;
var s=document.currentScript,L=s.getAttribute("data-l")||"ko";if(L==="auto")L=new URLSearchParams(location.search).get("l")||"ko";var G=s.getAttribute("data-g")||"world",A=s.getAttribute("data-a")||"";
if(!D.nav[L])L="en";
function e(t){return String(t).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
var st=document.createElement("style");st.textContent=__CSS__+__SUBCSS__;document.head.appendChild(st);
var nav=D.nav[L].map(function(x){var g=x[2],sub=(D.sub[L][g]||[]).filter(function(y){return y[1]!==x[0]}).map(function(y){return'<a href="'+e(y[1])+'">'+e(y[2])+'</a>'}).join("");return'<div class="nvg"><a href="'+e(x[0])+'"'+(g===G?' aria-current="page"':'')+'>'+e(x[1])+'</a><div class="nvd">'+sub+'</div></div>'}).join("");
var CS=window.GVH_SUB?window.GVH_SUB(L):null;var sub=CS?CS.map(function(x){return'<a href="'+e(x[0])+'">'+e(x[1])+'</a>'}).join(""):(D.sub[L][G]||[]).map(function(x){return'<a href="'+e(x[1])+'"'+(x[0]===A?' aria-current="page"':'')+'>'+e(x[2])+'</a>'}).join("");
var opts=Object.keys(D.lang).map(function(l){return'<option value="'+l+'"'+(l===L?' selected':'')+'>'+e(D.lang[l])+'</option>'}).join("");
var h='<div class="gvh" id="gvh"><div class="gtop"><div class="gin"><a class="gbrand" href="/'+L+'/"><img src="/assets/logo-h.webp" alt="GOV RADAR" width="120" height="40"></a><nav class="glinks" id="gvhl">'+nav+'</nav><div class="gr"><a class="navcta" href="/'+L+'/?stay=1#solutions">'+e(D.cta[L])+'</a><select aria-label="Language" id="gvhs">'+opts+'</select><a class="glog" href="/'+L+'/account/">'+e(D.login[L])+'</a><button class="gbur" id="gvhb" aria-label="'+e(D.menu[L])+'" aria-expanded="false"><span></span><span></span><span></span></button></div></div></div>'+(sub?'<nav class="subnav'+(CS?' toc':'')+'"><div class="in">'+sub+'</div></nav>':'')+'</div>';
document.write(h);
document.getElementById("gvhs").onchange=function(){var l=this.value,u=window.GVH_LANG_URL?window.GVH_LANG_URL(l):("/"+l+"/");location.href=u};
var b=document.getElementById("gvhb"),n=document.getElementById("gvhl");b.onclick=function(){var o=n.classList.toggle("open");b.setAttribute("aria-expanded",o)};
})();
__SPY__"""
    css = css + NAVCSS
    return js.replace("__SPY__", SPYJS).replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__CSS__", json.dumps(css)).replace("__SUBCSS__", json.dumps(SUBCSS))

SPYJS = '(function(){function spy(){var n=document.querySelector(".subnav.toc");if(!n)return;var box=n.querySelector(".in")||n,A=[].slice.call(n.querySelectorAll(\'a[href^="#"]\'));if(!A.length)return;\nvar S=A.map(function(a){return document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)))}),cur=-1,lock=0,vis={};\nfunction mark(k){if(k===cur)return;cur=k;A.forEach(function(a,i){if(i===k)a.setAttribute("aria-current","true");else a.removeAttribute("aria-current")});var a=A[k];if(a){var l=a.offsetLeft-(box.clientWidth-a.offsetWidth)/2;box.scrollTo({left:Math.max(0,l),behavior:"smooth"})}}\nA.forEach(function(a,i){a.addEventListener("click",function(ev){var s=S[i];if(!s||s.offsetParent===null)return;ev.preventDefault();lock=Date.now()+900;mark(i);var y=s.getBoundingClientRect().top+scrollY-118;scrollTo({top:y,behavior:"smooth"});try{history.replaceState(null,"",a.getAttribute("href"))}catch(e){}})});\nif(!("IntersectionObserver" in window))return;var io=new IntersectionObserver(function(es){es.forEach(function(e){vis[S.indexOf(e.target)]=e.isIntersecting});if(Date.now()<lock)return;var k=-1;for(var i=S.length-1;i>=0;i--)if(vis[i]&&S[i].offsetParent!==null){k=i;break}if(k<0){var y=scrollY+130;S.forEach(function(s,i){if(s&&s.offsetParent!==null&&s.getBoundingClientRect().top+scrollY<=y)k=i})}if(k<0&&scrollY<80)k=0;if(k>=0)mark(k)},{rootMargin:"-118px 0px -55% 0px"});S.forEach(function(s){if(s)io.observe(s)});}\nif(document.readyState==="loading")document.addEventListener("DOMContentLoaded",spy);else spy();})();'
SUBCSS = """.subnav{position:sticky;top:60px;z-index:19;background:#0b0b0b;border-bottom:1px solid #2a2a28}
.subnav .in{display:flex;flex-wrap:wrap;gap:4px 4px;min-height:44px;align-items:center;max-width:1200px;margin:0 auto;padding:4px max(16px,env(safe-area-inset-left))}
@media(max-width:760px){.subnav .in{gap:2px;padding:4px 10px}.subnav a{font-size:12.5px!important;padding:6px 9px!important}}
.subnav .in::-webkit-scrollbar{display:none}
.subnav a{flex:0 0 auto;white-space:nowrap;color:#bdbdb8;text-decoration:none;font-size:13.5px;padding:7px 12px;border-radius:999px;font-family:"WMM Nexon","NEXON Lv1 Gothic OTF","Apple SD Gothic Neo","Malgun Gothic",sans-serif}
.subnav a:hover{color:#fff;background:#1c1c1a}
.subnav a[aria-current]{color:#0b0b0b;background:#E3CC96;font-weight:700}
.gvh .subnav{position:static}
.subnav.multi{position:static}
"""

# ---- in-page table of contents as the second bar -------------------------------------------
import re as _re
SHORT = {
 "나라를 누르면 그 나라 정부의 모든 것이 열립니다": "세계 지도", "돈을 내기 전에, 받게 될 결과물을 먼저 보세요": "결과물 샘플",
 "AI에게 물어보는 것과 무엇이 다른가": "AI와 다른 점", "무엇을 어디까지 볼 수 있나": "이용 범위", "이런 분들이 여기서 사업을 만듭니다": "이용 고객",
 "재난·분쟁·사이버 공격 17가지를 움직이는 화면으로": "재난 17가지", "전시회·무역사절단 일정": "행사 일정", "마감이 다가오는 입찰": "마감 입찰",
 "지금 제안할 수 있는 사업": "제안할 사업", "마감일 순 열린 입찰": "열린 입찰", "지난 입찰과 여러 나라 반복 수요": "지난 입찰·반복 수요",
 "개발은행·국제기구": "개발은행·국제기구", "기관별 조달 포털": "조달 포털", "레이더에 잡힌 분야별 사업": "분야별 사업", "함께 일하는 방법": "함께 일하는 방법",
 "출처가 달린 상세 내용": "상세 내용", "국가별 대비 시나리오 (가정)": "대비 시나리오", "각국 대비 정책 — 사실 확인": "각국 대비 정책",
 "떠도는 주장 판정": "주장 판정", "무료·분석 회원·파트너십 비교": "회원 비교", "지금 주문할 수 있는 것": "주문 상품", "주문하면 이렇게 진행됩니다": "진행 순서",
}
def _short(t):
    t = _re.sub(r"<[^>]+>", "", t); t = _h.unescape(t).replace("⌛", "").strip()
    if t in SHORT: return SHORT[t]
    if t.endswith(" 한눈에 보기"): return "한눈에 보기"
    if t.lower().endswith(" at a glance"): return "At a glance"
    t = _re.sub(r"\s*\(\d+\)\s*$", "", t)
    for sep in (" — ", " – ", ": ", " · "):
        if sep in t and len(t) > 16: t = t.split(sep)[0]
    t = _re.sub(r"\s*\(.*?\)\s*$", "", t)
    return t

def toc_post(html, path=None):
    """Replace the sibling sub bar with this page's own headings (2+), adding ids to h2 that lack one."""
    a = html.find("<!--SUBNAV-->"); b = html.find("<!--/SUBNAV-->")
    if a < 0 or b < 0: return html
    m0 = html.find("<main>"); body = html[m0:] if m0 >= 0 else ""
    rd = _re.search(r'<nav class="rd-nav"[^>]*><div class="rd-in">(.*?)</div></nav>', body, _re.S)
    links = []
    dt = _re.findall(r'<[a-z0-9]+\b[^>]*\bid="([^"]+)"[^>]*\bdata-toc="([^"]+)"', body)
    if len(dt) >= 2:
        nav = '<nav class="subnav toc" aria-label="contents"><div class="in">' + "".join(f'<a href="#{_e(i)}">{_e(_h.unescape(t))}</a>' for i, t in dt) + "</div></nav>"
        return html[:a] + nav + html[b + len("<!--/SUBNAV-->"):]
    if rd:
        links = [(h_, _h.unescape(_re.sub("<[^>]+>", "", t))) for h_, t in _re.findall(r'<a href="(#[^"]+)">(.*?)</a>', rd.group(1))]
    else:
        n = [0]
        def addid(m):
            tag, inner = m.group(1), m.group(2)
            idm = _re.search(r'\bid="([^"]+)"', tag)
            if idm: hid = idm.group(1)
            else:
                n[0] += 1; hid = f"s{n[0]}"; tag = tag[:-1] + f' id="{hid}">'
            if "data-notoc" not in tag and _re.sub(r"<[^>]+>", "", inner).strip():
                links.append(("#" + hid, _short(inner)))
            return tag + inner + "</h2>"
        body2 = _re.sub(r"(<h2\b[^>]*>)(.*?)</h2>", addid, body, flags=_re.S)
        if len(links) >= 2: html = html[:m0] + body2
        a = html.find("<!--SUBNAV-->"); b = html.find("<!--/SUBNAV-->")
    if len(links) < 2:
        return html.replace("<!--SUBNAV-->", "").replace("<!--/SUBNAV-->", "")
    m_ = _re.match(r"^/([a-z]{2})/legal/([a-z]+)/index\.html$", path or "")
    if m_ and m_.group(1) in LEGAL:
        L_ = m_.group(1)
        a2 = "".join(f'<a href="/{L_}/legal/{k}/"{" aria-current=\"page\"" if k == m_.group(2) else ""}>{_e(t)}</a>' for k, t in zip(LEGAL_KEYS, LEGAL[L_]))
        return html[:a] + f'<nav class="subnav" aria-label="sub"><div class="in">{a2}</div></nav>' + html[b + len("<!--/SUBNAV-->"):]
    labs = page_labels(path, len(links), [t for _, t in links])
    links = [(h_, labs[i]) for i, (h_, _) in enumerate(links)]
    nav = '<nav class="subnav toc" aria-label="contents"><div class="in">' + "".join(f'<a href="{_e(h_)}">{_e(t)}</a>' for h_, t in links) + "</div></nav>"
    return html[:a] + nav + html[b + len("<!--/SUBNAV-->"):]

# ---- hand-written, natural short labels for each page's contents bar, by language -------------
def _sp(s): return [x.strip() for x in s.split("|")]
PAGE_TOC = {
 "": {"ko":_sp("세계 지도|마감 입찰|제안할 사업|결과물 샘플|지금 세계 상황|재난 17가지|재난 대비센터|AI와 다른 점|이용 범위|이용 고객|행사 일정"),
      "en":_sp("World map|Closing soon|Opportunities|Sample report|World now|17 hazards|Preparedness|Why not just AI|What you can see|Who uses it|Trade fairs"),
      "es":_sp("Mapa|Cierres próximos|Oportunidades|Informe de muestra|Situación actual|17 riesgos|Preparación|¿Por qué no una IA?|Qué puede ver|Quién lo usa|Ferias"),
      "fr":_sp("Carte|Clôtures proches|Opportunités|Exemple de rapport|Situation actuelle|17 risques|Préparation|Pourquoi pas une IA ?|Ce que vous voyez|Qui l'utilise|Salons"),
      "ar":_sp("الخريطة|تُغلق قريبًا|الفرص|نموذج تقرير|الوضع الآن|17 خطرًا|الاستعداد|لماذا لا يكفي الذكاء الاصطناعي|ما يمكنك رؤيته|من يستخدمه|المعارض"),
      "vi":_sp("Bản đồ|Sắp đóng thầu|Cơ hội|Báo cáo mẫu|Tình hình hiện nay|17 loại thảm họa|Phòng chống thiên tai|Khác gì hỏi AI|Xem được gì|Ai đang dùng|Hội chợ"),
      "id":_sp("Peta|Segera ditutup|Peluang|Contoh laporan|Situasi terkini|17 bahaya|Kesiapsiagaan|Mengapa bukan AI|Yang bisa dilihat|Siapa penggunanya|Pameran")},
 "mdb": {"ko":_sp("열린 입찰|지난 입찰·반복 수요|개발은행·국제기구|조달 포털|레이더 사업"),
      "en":_sp("Open tenders|Past & recurring|Development banks|Procurement portals|Tracked projects"),
      "es":_sp("Licitaciones abiertas|Anteriores y recurrentes|Bancos de desarrollo|Portales de compras|Proyectos detectados"),
      "fr":_sp("Appels ouverts|Passés et récurrents|Banques de développement|Portails d'achats|Projets suivis"),
      "ar":_sp("المناقصات المفتوحة|السابقة والمتكررة|بنوك التنمية|بوابات المشتريات|المشاريع المرصودة"),
      "vi":_sp("Gói thầu đang mở|Đã qua & lặp lại|Ngân hàng phát triển|Cổng mua sắm|Dự án theo dõi"),
      "id":_sp("Tender terbuka|Lalu & berulang|Bank pembangunan|Portal pengadaan|Proyek terpantau")},
 "solutions": {"ko":_sp("이용 고객|분야별 사업|함께 일하는 방법"),"en":_sp("Who uses it|Sectors|How we work"),"es":_sp("Quién lo usa|Sectores|Cómo trabajamos"),
      "fr":_sp("Qui l'utilise|Secteurs|Notre méthode"),"ar":_sp("من يستخدمه|القطاعات|طريقة عملنا"),"vi":_sp("Ai đang dùng|Lĩnh vực|Cách hợp tác"),"id":_sp("Siapa penggunanya|Sektor|Cara kerja kami")},
 "conflict": {"ko":_sp("지금 세계 상황|주요 분쟁 상세|분쟁 전체 목록|폭동·시위|대비 시나리오|각국 대비 정책|주장 판정|출처"),"en":_sp("Now|Key conflicts|All conflicts|Riots & unrest|Scenarios|National policies|Claims checked|Sources"),
      "es":_sp("Ahora|Conflictos clave|Todos los conflictos|Disturbios|Escenarios|Políticas nacionales|Bulos verificados|Fuentes"),"fr":_sp("Maintenant|Conflits majeurs|Tous les conflits|Émeutes|Scénarios|Politiques nationales|Rumeurs vérifiées|Sources"),
      "ar":_sp("الآن|أبرز النزاعات|كل النزاعات|الاضطرابات|السيناريوهات|السياسات الوطنية|ادعاءات تم التحقق منها|المصادر"),"vi":_sp("Hiện nay|Xung đột chính|Mọi xung đột|Bạo loạn|Kịch bản|Chính sách các nước|Kiểm chứng tin đồn|Nguồn"),
      "id":_sp("Saat ini|Konflik utama|Semua konflik|Kerusuhan|Skenario|Kebijakan nasional|Cek klaim|Sumber")},
 "prepare": {"ko":_sp("필수품 목록|비축 수량|실제 제품|꼭 지킬 것|출처"),"en":_sp("Essentials|Quantities|Products|Safety first|Sources"),"es":_sp("Lo esencial|Cantidades|Productos|Seguridad|Fuentes"),"fr":_sp("L'essentiel|Quantités|Produits|Sécurité|Sources"),
      "ar":_sp("الأساسيات|الكميات|المنتجات|السلامة أولًا|المصادر"),"vi":_sp("Đồ thiết yếu|Số lượng|Sản phẩm|An toàn|Nguồn"),"id":_sp("Barang penting|Jumlah|Produk|Keselamatan|Sumber")},
 "pricing": {"ko":_sp("회원 비교|주문 상품|진행 순서|신청서"),"en":_sp("Plans|Order now|How it works|Order form"),"es":_sp("Planes|Pedir ahora|Cómo funciona|Formulario"),
      "fr":_sp("Formules|Commander|Déroulement|Formulaire"),"ar":_sp("الخطط|اطلب الآن|كيف يتم الطلب|نموذج الطلب"),"vi":_sp("Gói dịch vụ|Đặt ngay|Quy trình|Mẫu đăng ký"),"id":_sp("Paket|Pesan sekarang|Cara kerja|Formulir")},
 "request": {"en":_sp("1. Choose|2. Details|3. Send"),"es":_sp("1. Elegir|2. Datos|3. Enviar"),"fr":_sp("1. Choisir|2. Détails|3. Envoyer"),"ar":_sp("1. اختر|2. التفاصيل|3. أرسل"),
      "vi":_sp("1. Chọn|2. Thông tin|3. Gửi"),"id":_sp("1. Pilih|2. Rincian|3. Kirim")},
 "sample": {"en":_sp("Summary|Priorities|Budgets|Opportunities|Tenders|Korean support|Risks|Next steps|Sources"),"es":_sp("Resumen|Prioridades|Presupuestos|Oportunidades|Licitaciones|Apoyo coreano|Riesgos|Próximos pasos|Fuentes"),
      "fr":_sp("Résumé|Priorités|Budgets|Opportunités|Appels d'offres|Soutien coréen|Risques|Prochaines étapes|Sources"),"ar":_sp("الملخص|الأولويات|الميزانيات|الفرص|المناقصات|الدعم الكوري|المخاطر|الخطوات التالية|المصادر"),
      "vi":_sp("Tóm tắt|Ưu tiên|Ngân sách|Cơ hội|Đấu thầu|Hỗ trợ Hàn Quốc|Rủi ro|Bước tiếp theo|Nguồn"),"id":_sp("Ringkasan|Prioritas|Anggaran|Peluang|Tender|Dukungan Korea|Risiko|Langkah berikut|Sumber")},
 "consortium": {"en":_sp("Who joins|How it works|Terms|Register"),"es":_sp("Quién participa|Cómo funciona|Condiciones|Inscribirse"),"fr":_sp("Qui participe|Fonctionnement|Conditions|S'inscrire"),
      "ar":_sp("من يشارك|كيف يعمل|الشروط|سجّل اهتمامك"),"vi":_sp("Ai tham gia|Cách hoạt động|Điều kiện|Đăng ký"),"id":_sp("Siapa ikut|Cara kerja|Ketentuan|Daftar")},
 "experts": {"en":_sp("How it works|Rates|Payment|Apply"),"es":_sp("Cómo funciona|Tarifas|Pagos|Solicitar"),"fr":_sp("Fonctionnement|Tarifs|Paiement|Postuler"),
      "ar":_sp("كيف يعمل|الأجور|الدفع|قدّم طلبك"),"vi":_sp("Cách hoạt động|Thù lao|Thanh toán|Đăng ký"),"id":_sp("Cara kerja|Tarif|Pembayaran|Daftar")},
 "contracts": {"ko":_sp("멤버십 계약|CONNECT 계약|컨소시엄 의향서|비밀유지 계약|대학·기관 계약|계약 요청"),"en":_sp("Membership|CONNECT intro|Consortium|NDA|Universities|Request"),"es":_sp("Membresía|Presentación CONNECT|Consorcio|Confidencialidad|Universidades|Solicitar"),
      "fr":_sp("Adhésion|Mise en relation|Consortium|Confidentialité|Universités|Demander"),"ar":_sp("العضوية|تعريف CONNECT|الكونسورتيوم|عدم الإفصاح|الجامعات|اطلب عقدًا"),
      "vi":_sp("Hội viên|Giới thiệu CONNECT|Liên danh|Bảo mật|Đại học|Yêu cầu"),"id":_sp("Keanggotaan|Perkenalan CONNECT|Konsorsium|Kerahasiaan|Universitas|Minta kontrak")},
}
LEGAL = {"ko":_sp("이용약관|개인정보 처리방침|환불 규정|면책 고지"),"en":_sp("Terms|Privacy|Refunds|Disclaimer"),"es":_sp("Términos|Privacidad|Reembolsos|Aviso legal"),
 "fr":_sp("Conditions|Confidentialité|Remboursements|Avertissement"),"ar":_sp("الشروط|الخصوصية|الاسترداد|إخلاء المسؤولية"),"vi":_sp("Điều khoản|Quyền riêng tư|Hoàn tiền|Miễn trừ"),"id":_sp("Ketentuan|Privasi|Pengembalian dana|Penafian")}
LEGAL_KEYS = ["terms", "privacy", "refund", "disclaimer"]
# country pages: fix the two headings that read badly when cut
CTRY = {"glance": {"ko":"한눈에 보기","en":"At a glance","es":"De un vistazo","fr":"En bref","ar":"لمحة سريعة","vi":"Tổng quan","id":"Sekilas"},
        "kr": {"ko":"한국 기업 기회","en":"For Korean firms","es":"Para empresas coreanas","fr":"Pour les entreprises coréennes","ar":"للشركات الكورية","vi":"Cho doanh nghiệp Hàn","id":"Untuk perusahaan Korea"}}

def page_labels(path, n, auto):
    m = _re.match(r"^/([a-z]{2})/(.*?)/?index\.html$", path or "")
    if not m: return auto
    L, pg = m.group(1), m.group(2).strip("/")
    t = (PAGE_TOC.get(pg) or {}).get(L)
    if t and len(t) == n: return t
    if pg.count("/") == 0 and pg and pg not in PAGE_TOC and pg not in SEG2G and pg not in ("verify", "embed", "feeds", "region") and n >= 6:   # country / region pages
        out = list(auto)
        if out: out[0] = CTRY["glance"][L] if L in CTRY["glance"] else out[0]
        if len(out) > 1 and (out[1].startswith("What a Korean") or out[1].startswith("한국 기업이")): out[1] = CTRY["kr"].get(L, out[1])
        return [x.replace("…", "") for x in out]
    return [x for x in auto]
