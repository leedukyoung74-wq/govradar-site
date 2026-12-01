#!/usr/bin/env python3
"""GOV RADAR 체험 첫 화면 /start/ (한국어) · /start/en/ — 구경 → 맞춤 기회 3건 → 무료 가입 → 회원 전환.
게시 때 data_branch 의 입찰(feeds/tenders.json)·상황판(hz/hazards.json)·제목 번역(tr/titles.json)으로 만든다(AI 사용 없음).
사용: python3 tools/start_page.py cf/public"""
import json, os, sys, datetime, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data_branch")
SEC = [("infra", "인프라·건설", "Infrastructure"), ("digital", "디지털·IT", "Digital and IT"), ("energy", "에너지", "Energy"),
       ("health", "보건·의료", "Health"), ("trade", "물품·무역", "Goods and trade"), ("water", "물·환경", "Water and environment"),
       ("edu", "교육", "Education")]

U = {
    "ko": dict(
        title="GOV RADAR 체험 — 내 업종·나라 맞춤 해외 정부 입찰", desc="업종과 관심 나라를 고르면 지금 열려 있는 해외 정부·국제기구 입찰 중 맞는 기회 3건을 가입 없이 바로 보여 드립니다.",
        kick="GOV RADAR · 무료 체험", h1="우리 회사에 맞는 해외 정부 입찰,<br>지금 3건을 바로 보여 드립니다",
        lead="업종과 관심 나라만 고르세요. 가입 없이, 오늘 열려 있는 공식 공고 중에서 골라 드립니다.",
        s_open="열린 공고", s_new="오늘 새로", s_urg="마감 임박(3일 내)", s_ctr="나라", upd="자료 기준",
        q1="1. 업종", q2="2. 관심 나라 (최대 3곳, 비우면 전체)", all="전체", pick="나라 검색·선택", go="맞춤 기회 보기",
        res="맞춤 기회", res_n="조건에 맞는 열린 공고 {n}건", none="지금 조건에 맞는 열린 공고가 없습니다. 나라를 비우거나 업종을 바꿔 보세요.",
        newsince="지난 방문 이후 새 기회 {n}건", dl="마감", dleft="D-{n}", today="오늘 마감", src="원문 보기 ↗", buyer="발주",
        lock_t="같은 조건 기회가 {n}건 더 있습니다",
        lock_anon="무료 회원가입만 하면 전체 목록을 보고, 관심 나라를 저장하고, 주간 알림을 받을 수 있습니다.",
        lock_free="분석 회원(M1)이면 {n}건 전체와 공고 원문·마감 알림, 그리고 'AI 빠른 검토' 월 2건(이 공고에 지원할 만한지)이 포함됩니다.",
        b_signup="무료로 가입하고 전체 보기", b_login="이미 회원이에요 · 로그인", b_m1="월 20,000원(VAT 별도)으로 전체 열기", b_fit="이 공고 적합도 검토받기",
        h_live="지금 세계에서 일어나는 일 — 실시간", m_live="전쟁·재난·감염병·사이버", m_cy="뉴스에 나온 사이버 사건", h_risk="이번 주 세계 위험", more_live="세계 상황 전체 보기 →", h_2027="2027년, 무엇이 바뀌나", t_2027="이코노미스트 10대 전망과 한국 기업 영향을 한 화면에.", more_2027="2027 핵심 보기 →",
        h_cmp="무료와 회원의 차이", cmp=[["", "둘러보기", "무료 회원(M0)", "분석 회원(M1)"],
                                    ["맞춤 기회", "3건", "10건 + 저장", "전체"],
                                    ["관심 나라 저장·주간 알림", "—", "✓", "✓"],
                                    ["공고 원문·마감 알림", "—", "—", "✓"],
                                    ["AI 빠른 검토(지원할 만한지)", "—", "—", "월 2건"],
                                    ["요금", "무료", "무료", "월 20,000원 (VAT 별도)"]],
        h_next="더 큰 일은 WMM이 함께합니다", next=[("진출 브리프·적합도 검토", "/ko/pricing/?p=brief#order", "상담 후 견적"), ("제안서·영문 서류 제작", "https://www.wmm-hoa.com/business-studio/", "Business Studio"), ("WMM + 컨소시엄 공동 수주", "https://www.wmm-hoa.com/projects/", "본사 프로젝트")],
        note="공고는 각 기관 원문을 매일 자동으로 모은 것입니다. 지원 전에 반드시 원문과 마감 시각을 확인하세요. 수주를 보장하지 않습니다.",
        pricing="/ko/pricing/?p=member#order", fit="/ko/pricing/?p=fit#order", sig="/signals/#w2027", live="/live/", lang="ko"),
    "en": dict(
        title="Try GOV RADAR — government tenders matched to your sector and countries", desc="Pick your sector and target countries and see three open government and multilateral tenders that fit, without signing up.",
        kick="GOV RADAR · free trial", h1="Government tenders that fit your business —<br>three of them, right now",
        lead="Choose your sector and countries. No sign-up: we pick from official notices that are open today.",
        s_open="Open notices", s_new="New today", s_urg="Closing within 3 days", s_ctr="Countries", upd="Data as of",
        q1="1. Sector", q2="2. Countries (up to 3, leave empty for all)", all="All", pick="Search and add a country", go="Show my matches",
        res="Your matches", res_n="{n} open notices match", none="No open notices match right now. Clear the countries or try another sector.",
        newsince="{n} new since your last visit", dl="Closes", dleft="{n} days left", today="Closes today", src="Original notice ↗", buyer="Buyer",
        lock_t="{n} more opportunities match",
        lock_anon="Sign up free to see the full list, save your countries and get a weekly alert.",
        lock_free="Analysis members (M1) get all {n}, original notices and deadline alerts, plus two 'AI quick reviews' a month (is this tender worth bidding for?).",
        b_signup="Sign up free and see all", b_login="Already a member · Sign in", b_m1="Unlock all for US$20/month", b_fit="Get a fit review for this tender",
        h_live="What is happening in the world — live", m_live="War, disasters, epidemics, cyber", m_cy="Cyber incidents in the news", h_risk="World risks this week", more_live="See the world situation →", h_2027="What changes in 2027", t_2027="The Economist's ten themes and what they mean for business, on one page.", more_2027="See 2027 key →",
        h_cmp="Free versus member", cmp=[["", "Browse", "Free member (M0)", "Analysis member (M1)"],
                                        ["Matched opportunities", "3", "10 + save", "All"],
                                        ["Saved countries and weekly alert", "—", "✓", "✓"],
                                        ["Original notices and deadline alerts", "—", "—", "✓"],
                                        ["AI quick review (worth bidding?)", "—", "—", "2 a month"],
                                        ["Price", "Free", "Free", "US$20 a month"]],
        h_next="For bigger work, WMM joins you", next=[("Market brief and fit review", "/en/pricing/?p=brief#order", "Quote after a call"), ("Proposals and English documents", "https://www.wmm-hoa.com/business-studio/en", "Business Studio"), ("WMM + Consortium bids", "https://www.wmm-hoa.com/projects/?lang=en", "HQ projects")],
        note="Notices are collected automatically every day from each agency's original page. Always check the original and its closing time before you bid. We do not guarantee awards.",
        pricing="/en/pricing/?p=member#order", fit="/en/pricing/?p=fit#order", sig="/signals/en/#w2027", live="/live/en/", lang="en"),
}

CSS = """@font-face{font-family:"WMM Nexon";font-weight:400;font-display:swap;src:local("NEXON Lv1 Gothic OTF"),url("/assets/fonts/NEXONLv1GothicOTF.woff") format("woff")}
@font-face{font-family:"WMM Nexon";font-weight:700;font-display:swap;src:local("NEXON Lv1 Gothic OTF Bold"),url("/assets/fonts/NEXONLv1GothicOTFBold.woff") format("woff")}
:root{--ink:#0B1F3A;--gold:#C8A96A;--gold2:#9d7626;--bg:#F6F4EF;--card:#fff;--muted:#5B6472;--line:#E3DED3;--ok:#12805C;--warn:#B4541A}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#1A1F27;font-family:"WMM Nexon","Apple SD Gothic Neo","Malgun Gothic",sans-serif;line-height:1.6}
.w{max-width:1120px;margin:0 auto;padding-left:max(18px,env(safe-area-inset-left,0px));padding-right:max(18px,env(safe-area-inset-right,0px))}
.hero{background:var(--ink);color:#fff;padding:64px 0 40px}.hero .k{color:var(--gold);font-weight:700;letter-spacing:.12em;font-size:13px;margin:0 0 14px}
.hero h1{font-size:clamp(28px,4.2vw,46px);line-height:1.25;margin:0 0 16px;text-wrap:balance}.hero p.l{font-size:18px;color:rgba(255,255,255,.82);margin:0 0 26px;max-width:40em}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin:0}.stats div{background:rgba(255,255,255,.08);border:1px solid rgba(200,169,106,.35);border-radius:12px;padding:10px 16px;min-width:120px}
.stats b{display:block;font-size:24px;color:#fff}.stats span{font-size:13px;color:rgba(255,255,255,.7)}.upd{font-size:13px;color:rgba(255,255,255,.55);margin-top:10px}
.pick{background:var(--card);border-radius:16px;box-shadow:0 10px 30px rgba(11,31,58,.12);padding:26px;margin:-22px auto 0;position:relative}
.pick h2{font-size:16px;margin:0 0 10px;color:var(--ink)}.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}
.chips button{font:inherit;font-size:15px;border:1.5px solid var(--line);background:#fff;border-radius:999px;padding:8px 16px;cursor:pointer;color:#1A1F27}
.chips button[aria-pressed=true]{background:var(--ink);color:#fff;border-color:var(--ink)}
.ctr{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.ctr input{font:inherit;font-size:16px;border:1.5px solid var(--line);border-radius:10px;padding:9px 12px;min-width:0;width:240px;max-width:100%}
.tag{background:#F0EBDF;border-radius:999px;padding:6px 10px 6px 14px;font-size:14px;display:inline-flex;gap:6px;align-items:center}.tag button{border:0;background:none;font-size:16px;cursor:pointer;color:var(--muted)}
.go{margin-top:20px;font:inherit;font-weight:700;font-size:17px;background:var(--gold);color:var(--ink);border:0;border-radius:999px;padding:13px 28px;cursor:pointer}
.res{padding:40px 0 10px}.res h2{font-size:24px;margin:0 0 4px;color:var(--ink)}.res .n{color:var(--muted);margin:0 0 6px}.res .nw{display:inline-block;background:#E8F4EE;color:var(--ok);font-weight:700;border-radius:999px;padding:3px 12px;font-size:14px;margin:4px 0 14px}
.list{display:grid;gap:12px}.it{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 18px}
.it .m{font-size:13.5px;color:var(--muted)}.it .m b{color:var(--ink)}.it h3{font-size:17px;margin:2px 0;grid-column:1/-1;overflow-wrap:anywhere}.it .tk{grid-column:1/-1;color:var(--muted);font-size:14.5px;margin:0}
.it .d{font-weight:700;color:var(--warn);font-size:14px;white-space:nowrap;text-align:end}.it .a{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:14px;font-size:14px}.it .a a{color:var(--ink);font-weight:700}
.it.lk{filter:blur(3px);user-select:none;pointer-events:none;opacity:.7}
.lock{background:var(--ink);color:#fff;border-radius:16px;padding:26px;margin:4px 0 0}.lock h3{margin:0 0 8px;font-size:21px;color:var(--gold)}.lock p{margin:0 0 18px;color:rgba(255,255,255,.85)}
.btn{display:inline-block;font:inherit;font-weight:700;font-size:16px;border-radius:999px;padding:12px 24px;text-decoration:none;cursor:pointer;border:2px solid transparent}
.b1{background:var(--gold);color:var(--ink)}.b2{background:transparent;color:#fff;border-color:rgba(255,255,255,.5);margin-left:6px}
.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;padding:40px 0}.box{background:var(--card);border-radius:16px;padding:24px;border:1px solid var(--line)}
.box h2{font-size:20px;margin:0 0 12px;color:var(--ink)}.box ul{margin:0 0 12px;padding-left:18px}.box li{margin:4px 0}.box a{font-weight:700;color:var(--ink)}
.cmp{overflow-x:auto;background:var(--card);border-radius:16px;border:1px solid var(--line);padding:6px 10px}.cmp table{width:100%;border-collapse:collapse;min-width:560px}
.cmp th,.cmp td{padding:12px 10px;border-bottom:1px solid var(--line);text-align:center;font-size:15px}.cmp td:first-child,.cmp th:first-child{text-align:start}.cmp th:last-child,.cmp td:last-child{background:#FBF6EA;font-weight:700}
.sec{padding:10px 0 40px}.sec>h2{font-size:22px;color:var(--ink)}.nx{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.nx a{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;text-decoration:none;color:#1A1F27}.nx b{display:block;font-size:17px;color:var(--ink)}.nx span{font-size:14px;color:var(--muted)}
.lv2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.lv2 figure{margin:0}.lv2 figcaption{font-weight:700;color:var(--ink);margin:0 0 8px;display:flex;justify-content:space-between;gap:10px}.lv2 figcaption a{font-size:14px;color:var(--gold2)}.lv2 iframe{display:block;width:100%;height:480px;border:0;border-radius:14px;background:#05070a}
.sf{background:#0B1F3A;color:rgba(255,255,255,.75);padding:28px 0 36px;font-size:13.5px}.sf nav{display:flex;flex-wrap:wrap;gap:8px 18px;margin-bottom:10px}.sf a{color:#fff}.sf p{margin:0}
.note{font-size:13.5px;color:var(--muted);padding:0 0 50px}
@media(max-width:760px){.lv2{grid-template-columns:none}.lv2 iframe{height:380px}.grid2,.nx{grid-template-columns:none}.hero{padding:44px 0 36px}.pick{padding:20px}.b2{margin:10px 0 0}.it{grid-template-columns:none}.it .d{text-align:start}}"""

JS = r"""(function(){var L=window.ST_L,T=window.ST_T,KEY="wmm.start.v1",D=null,st={sec:"",ctr:[],seen:[]};
function e(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function hit(ev){try{var b=JSON.stringify({e:ev,l:L});if(navigator.sendBeacon)navigator.sendBeacon("/api/hit",new Blob([b],{type:"application/json"}));else fetch("/api/hit",{method:"POST",body:b,keepalive:true})}catch(x){}}
try{var s=JSON.parse(localStorage.getItem(KEY)||"null");if(s){st.sec=s.sec||"";st.ctr=s.ctr||[];st.seen=s.seen||[]}}catch(x){}
function save(){try{localStorage.setItem(KEY,JSON.stringify(st))}catch(x){}}
function tier(){try{var t=window.WMMAuth&&WMMAuth.tier();if(!t)return"anon";return /^(m[1-5]|admin|uni|edu|youth)$/.test(t)?"paid":"free"}catch(x){return"anon"}}
var today=new Date(Date.now()+9*3600e3).toISOString().slice(0,10);
function days(d){return Math.round((Date.parse(d)-Date.parse(today))/864e5)}
function chips(){var h='<button type="button" data-s="" aria-pressed="'+(!st.sec)+'">'+e(T.all)+'</button>';D.sec.forEach(function(s){h+='<button type="button" data-s="'+s[0]+'" aria-pressed="'+(st.sec===s[0])+'">'+e(s[1])+'</button>'});
 var c=document.getElementById("secs");c.innerHTML=h;c.querySelectorAll("button").forEach(function(b){b.onclick=function(){st.sec=b.dataset.s;chips();hit("pick")}})}
function tags(){document.getElementById("tags").innerHTML=st.ctr.map(function(i){return'<span class="tag">'+e(D.cn[i]||i)+'<button type="button" aria-label="x" data-i="'+i+'">×</button></span>'}).join("");
 document.querySelectorAll("#tags button").forEach(function(b){b.onclick=function(){st.ctr=st.ctr.filter(function(x){return x!==b.dataset.i});tags()}})}
function card(x,lk){var n=days(x.d),dd=n<=0?T.today:T.dleft.replace("{n}",n);
 return'<article class="it'+(lk?' lk':'')+'"><div class="m"><b>'+e(D.cn[x.i]||x.i)+'</b> · '+e(x.s)+(x.b?' · '+e(T.buyer)+' '+e(x.b):'')+'</div><div class="d">'+e(T.dl)+' '+e(x.d)+' · '+dd+'</div><h3>'+e(lk?"••••••••••••••••••••••••":(x.tk||x.t))+'</h3>'+(!lk&&x.tk&&x.tk!==x.t?'<p class="tk">'+e(x.t)+'</p>':'')+(lk?'':'<div class="a"><a href="'+e(x.u)+'" target="_blank" rel="noopener nofollow">'+e(T.src)+'</a><a href="'+T.fit+'" data-h="fit">'+e(T.b_fit)+'</a></div>')+'</article>'}
function show(){var m=D.items.filter(function(x){return(!st.sec||x.x.indexOf(st.sec)>=0)&&(!st.ctr.length||st.ctr.indexOf(x.i)>=0)&&days(x.d)>=0}).sort(function(a,b){return a.d<b.d?-1:a.d>b.d?1:0});
 var t=tier(),cap=t==="paid"?1e9:t==="free"?10:3,box=document.getElementById("out"),nw=m.filter(function(x){return st.seen.length&&st.seen.indexOf(x.u)<0}).length;
 var h='<h2>'+e(T.res)+'</h2><p class="n">'+e(T.res_n.replace("{n}",m.length))+'</p>'+(nw?'<span class="nw">'+e(T.newsince.replace("{n}",nw))+'</span>':'');
 if(!m.length)h+='<p>'+e(T.none)+'</p>';
 h+='<div class="list">'+m.slice(0,cap).map(function(x){return card(x,0)}).join("");
 var rest=m.length-Math.min(cap,m.length);
 if(rest>0){h+=m.slice(cap,cap+2).map(function(x){return card(x,1)}).join("");
  h+='<div class="lock"><h3>'+e(T.lock_t.replace("{n}",rest))+'</h3><p>'+e((t==="anon"?T.lock_anon:T.lock_free).replace("{n}",m.length))+'</p>'+(t==="anon"?'<button class="btn b1" type="button" data-h="signup">'+e(T.b_signup)+'</button><button class="btn b2" type="button" data-h="login">'+e(T.b_login)+'</button>':'<a class="btn b1" href="'+T.pricing+'" data-h="m1">'+e(T.b_m1)+'</a>')+'</div>';hit("lock_view")}
 h+='</div>';box.innerHTML=h;box.hidden=false;
 box.querySelectorAll("[data-h]").forEach(function(b){b.addEventListener("click",function(){var k=b.dataset.h;hit(k+"_click");if(k==="signup"||k==="login"){if(window.WMMAuth)WMMAuth.open(k);else location.href=(L==="ko"?"/ko/":"/en/")+"account/?auth="+k}})});
 st.seen=m.slice(0,300).map(function(x){return x.u});save()}
function list(q){var dl=document.getElementById("cl");dl.innerHTML=D.ctrs.map(function(c){return'<option value="'+e(D.cn[c[0]])+'">'}).join("")}
document.getElementById("cin").addEventListener("change",function(){var v=this.value.trim(),i=Object.keys(D.cn).find(function(k){return D.cn[k]===v||k===v.toUpperCase()});if(i&&st.ctr.indexOf(i)<0&&st.ctr.length<3){st.ctr.push(i);tags();hit("pick")}this.value=""});
document.getElementById("go").onclick=function(){save();show();hit("match");document.getElementById("out").scrollIntoView({behavior:"smooth",block:"start"})};
fetch(window.ST_DATA,{cache:"no-store"}).then(function(r){return r.json()}).then(function(d){D=d;chips();tags();list();if(st.seen.length||st.sec||st.ctr.length)show();fresh()});
// 2026-12-01: 게시 때 만든 자료가 수집보다 먼저 굳어 '어제 자료'로 보이던 문제 — 열 때마다 최신 공개 자료(data 브랜치)로 갱신
function fresh(){var R="https://raw.githubusercontent.com/leedukyoung74-wq/govradar-site/data/";
 function g(f){return fetch(R+f,{cache:"no-store"}).then(function(r){if(!r.ok)throw 0;return r.json()})}
 Promise.all([g("feeds/tenders.json"),g("feeds/today.json").catch(function(){return null}),g("tr/titles.json").catch(function(){return {items:{}}})]).then(function(a){var tn=a[0],td=a[1],tr=(a[2]&&a[2].items)||{};
  if(!tn||!tn.items||!(String(tn.updated||"")>String(D.updated||"")))return;
  var items=[],cn={},cnt={};tn.items.forEach(function(x){var d=String(x.deadline||"").slice(0,10);if(!d||d<today||!x.url)return;var i=x.iso||"",n=x.n||{},t=String(x.title||"").trim().slice(0,220),tk=String(((tr[x.title||""]||{})[L])||"").slice(0,220);
   cn[i]=n[L]||n.en||D.cn[i]||i;cnt[i]=(cnt[i]||0)+1;items.push({i:i,t:t,tk:tk!==t?tk:"",b:String(x.buyer||"").slice(0,80),d:d,u:x.url,s:x.source||"",x:x.sec||[]})});
  if(!items.length)return;D.items=items;D.cn=cn;D.updated=tn.updated;D.ctrs=Object.keys(cnt).filter(Boolean).map(function(k){return[k,cnt[k]]}).sort(function(a,b){return b[1]-a[1]});
  function setk(k,v){var b=document.querySelector('.stats [data-k="'+k+'"]');if(b&&v!=null)b.textContent=v}
  var nn=(td&&td.n)||{};setk("open",items.length);setk("ctr",D.ctrs.length);if(td&&String(td.updated||"")>=String(tn.updated||"").slice(0,13)){setk("new",nn.new);setk("urg",nn.urgent)}
  var u=document.getElementById("st-upd");if(u)u.textContent=String(tn.updated).replace("T"," ").replace("Z","");
  list();if(!document.getElementById("out").hidden)show()}).catch(function(){})}
hit("view");var n=0,iv=setInterval(function(){if(window.WMMAuth&&WMMAuth.onChange){clearInterval(iv);WMMAuth.onChange(function(){if(D&&!document.getElementById("out").hidden)show()})}if(++n>40)clearInterval(iv)},250);
})();"""


CONTACT = "leedukyoung74" + "@" + "gmail.com"


def esc(s):
    return html.escape(str(s), quote=True)


def load(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def build(out):
    tn = load(os.path.join(DB, "feeds", "tenders.json"), {"items": []})
    td = load(os.path.join(DB, "feeds", "today.json"), {"n": {}})
    hz = load(os.path.join(DB, "hz", "hazards.json"), {"hotspots": []})
    tr = (load(os.path.join(DB, "tr", "titles.json"), {"items": {}}) or {}).get("items", {})
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    for L in ("ko", "en"):
        u = U[L]
        items, cn, cnt = [], {}, {}
        for x in tn.get("items", []):
            d = (x.get("deadline") or "")[:10]
            if not d or d < now or not x.get("url"):
                continue
            i = x.get("iso") or ""
            n = x.get("n") or {}
            cn[i] = n.get(L) or n.get("en") or i
            cnt[i] = cnt.get(i, 0) + 1
            t = (x.get("title") or "").strip()[:220]
            tk = ((tr.get(x.get("title") or "") or {}).get(L) or "")[:220]
            items.append({"i": i, "t": t, "tk": tk if tk != t else "", "b": (x.get("buyer") or "")[:80], "d": d, "u": x["url"], "s": x.get("source") or "", "x": x.get("sec") or []})
        data = {"updated": tn.get("updated", ""), "sec": [[k, ko if L == "ko" else en] for k, ko, en in SEC], "cn": cn,
                "ctrs": sorted(([k, v] for k, v in cnt.items() if k), key=lambda z: -z[1]), "items": items}
        d = os.path.join(out, "start") if L == "ko" else os.path.join(out, "start", "en")
        os.makedirs(d, exist_ok=True)
        json.dump(data, open(os.path.join(d, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        nn = td.get("n") or {}
        stats = "".join(f"<div><b data-k=\"{key}\">{v}</b><span>{esc(k)}</span></div>" for key, v, k in (
            ("open", len(items), u["s_open"]), ("new", nn.get("new", "—"), u["s_new"]), ("urg", nn.get("urgent", "—"), u["s_urg"]), ("ctr", len(cnt), u["s_ctr"])))
        risks = "".join(f"<li><b>{esc(h.get(L) or h.get('ko'))}</b> — {esc((h.get('status_' + L) or h.get('status_ko') or '').split(' · ')[0])}</li>" for h in hz.get("hotspots", [])[:3])
        cmp = "<table><thead><tr>" + "".join(f"<th>{esc(c)}</th>" for c in u["cmp"][0]) + "</tr></thead><tbody>" + "".join(
            "<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in u["cmp"][1:]) + "</tbody></table>"
        nx = "".join(f'<a href="{esc(h)}"><b>{esc(a)}</b><span>{esc(s)}</span></a>' for a, h, s in u["next"])
        tjs = {k: u[k] for k in ("all", "res", "res_n", "none", "newsince", "dl", "dleft", "today", "src", "buyer", "lock_t", "lock_anon", "lock_free", "b_signup", "b_login", "b_m1", "b_fit", "pricing", "fit")}
        alt = '<link rel="alternate" hreflang="ko" href="https://radar.wmm-hoa.com/start/"><link rel="alternate" hreflang="en" href="https://radar.wmm-hoa.com/start/en/">'
        page = f"""<!doctype html><html lang="{L}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(u['title'])}</title><meta name="description" content="{esc(u['desc'])}">{alt}
<link rel="canonical" href="https://radar.wmm-hoa.com/start/{'' if L == 'ko' else 'en/'}"><meta property="og:title" content="{esc(u['title'])}"><meta property="og:description" content="{esc(u['desc'])}"><meta property="og:image" content="https://radar.wmm-hoa.com/assets/og.jpg">
<style>{CSS}</style></head><body>
<script>window.GVH_LANG_URL=function(l){{return l==="ko"?"/start/":"/start/en/"}};</script><script src="/assets/gvhdr.js" data-l="{L}" data-g="home" data-a="start"></script>
<main>
<section class="hero"><div class="w"><p class="k">{esc(u['kick'])}</p><h1>{u['h1']}</h1><p class="l">{esc(u['lead'])}</p>
<div class="stats">{stats}</div><p class="upd">{esc(u['upd'])} <span id="st-upd">{esc(tn.get('updated', '').replace('T', ' ').replace('Z', ''))}</span> UTC</p></div></section>
<div class="w"><section class="pick" aria-label="{esc(u['go'])}"><h2>{esc(u['q1'])}</h2><div class="chips" id="secs"></div>
<h2>{esc(u['q2'])}</h2><div class="ctr"><input id="cin" list="cl" placeholder="{esc(u['pick'])}" autocomplete="off"><datalist id="cl"></datalist><span id="tags"></span></div>
<button class="go" id="go" type="button">{esc(u['go'])}</button></section>
<section class="res" id="out" hidden aria-live="polite"></section>
<section class="sec" style="padding-top:30px"><h2>{esc(u['h_live'])}</h2><div class="lv2"><figure><figcaption>{esc(u['m_live'])}<a href="{'/live/' if L == 'ko' else '/live/en/'}?embed=1&amp;full=1" target="_blank" rel="noopener">{'크게 보기' if L == 'ko' else 'Full screen'}</a></figcaption><iframe src="{'/live/' if L == 'ko' else '/live/en/'}?embed=1" loading="lazy" title="{esc(u['m_live'])}"></iframe></figure><figure><figcaption>{esc(u['m_cy'])}<a href="{'/cyber/' if L == 'ko' else '/cyber/en/'}?embed=1&amp;full=1" target="_blank" rel="noopener">{'크게 보기' if L == 'ko' else 'Full screen'}</a></figcaption><iframe src="{'/cyber/' if L == 'ko' else '/cyber/en/'}?embed=1" loading="lazy" title="{esc(u['m_cy'])}"></iframe></figure></div></section>
<div class="grid2"><div class="box"><h2>{esc(u['h_risk'])}</h2><ul>{risks}</ul><a href="{u['live']}">{esc(u['more_live'])}</a></div>
<div class="box"><h2>{esc(u['h_2027'])}</h2><p>{esc(u['t_2027'])}</p><a href="{u['sig']}">{esc(u['more_2027'])}</a></div></div>
<section class="sec"><h2>{esc(u['h_cmp'])}</h2><div class="cmp">{cmp}</div></section>
<section class="sec"><h2>{esc(u['h_next'])}</h2><div class="nx">{nx}</div></section>
<p class="note">{esc(u['note'])}</p></div>
<footer class="sf"><div class="w"><nav><a href="/{L}/legal/terms/">{'이용약관' if L == 'ko' else 'Terms'}</a><a href="/{L}/legal/privacy/">{'개인정보 처리방침' if L == 'ko' else 'Privacy'}</a><a href="/{L}/legal/refund/">{'환불 정책' if L == 'ko' else 'Refunds'}</a><a href="/support/{'' if L == 'ko' else '?lang=en'}">{'고객지원' if L == 'ko' else 'Help'}</a></nav><p>{'월드메이킹멤버스 주식회사 · 대표 이덕영 · 사업자등록번호 589-88-01039 · 통신판매업신고 제2024-서울서초-2185호' if L == 'ko' else 'World Making Members Co., Ltd. · CEO Duk Young Lee · Business reg. No. 589-88-01039 · Mail-order reg. No. 2024-Seoul Seocho-2185'} · <a href="https://www.ftc.go.kr/bizCommPop.do?wrkr_no=5898801039" target="_blank" rel="noopener">{'사업자정보확인' if L == 'ko' else 'Verify business'}</a> · {CONTACT}</p></div></footer>
</main>
<script>window.RADAR_LANG="{L}";window.ST_L="{L}";window.ST_DATA="/start/{'' if L == 'ko' else 'en/'}data.json";window.ST_T={json.dumps(tjs, ensure_ascii=False)};</script>
<script src="/assets/auth.js" defer></script><script>{JS}</script>
</body></html>"""
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page)
    print(f"start_page: {len(items)} open notices, {len(cnt)} countries")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "cf", "public"))
