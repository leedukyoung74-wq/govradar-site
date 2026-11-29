#!/usr/bin/env python3
"""/signals/ 맨 위 '2027 핵심' 블록을 한국어·영어로 만든다.
- 한국어: cf/extra/signals/index.html 의 WMM_WORLD_AHEAD_2027 표시 사이를 바꾼다.
- 영어: cf/extra/signals/w2027.en.html 로 쓰고 tools/signals_i18n.py 가 영어 화면에 넣는다.
자료: 이코노미스트 공식 발표(2026-11-16)·해석 글·팩트체크. 표지 원본 이미지는 싣지 않는다(저작권)."""
import html, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIG = os.path.join(ROOT, "cf", "extra", "signals")
RES = os.path.join(ROOT, "cf", "extra", "ko", "world-ahead-2027", "world_ahead_2027_research.json")
OFFICIAL = "https://www.economistgroup.com/press-centre/the-economist/the-economist-launches-the-world-ahead-2027-heralding-the-post-trump-era-amid-upheaval-from-bond-markets-and-ai"

# 해석 출처 (이름, 종류ko, 종류en, 주소)
S = {
    "EG": ("Economist Group 공식 발표", "Economist Group press release", "공식", "Official", OFFICIAL),
    "CSD": ("Common Sense Desk", "Common Sense Desk", "해설", "Explainer", "https://commonsensedesk.com/news/economist-world-ahead-2027-cover-what-the-pictures-really-mean/"),
    "CC": ("Cultura Colectiva", "Cultura Colectiva", "해설", "Explainer", "https://culturacolectiva.com/en/history/economist-world-ahead-2027-cover-symbols-explained/"),
    "VC": ("Vigilant Citizen", "Vigilant Citizen", "상징 해석", "Symbol reading", "https://vigilantcitizen.com/vigilantreport/the-dark-predictions-of-the-economists-the-world-ahead-2027/"),
    "WP": ("Western Pips", "Western Pips", "시장 해석", "Market reading", "https://westernpips.com/economist-2027-hidden-symbols.html"),
    "FF": ("Freedom Faction (Substack)", "Freedom Faction (Substack)", "개인 해석", "Personal reading", "https://freedomfaction.substack.com/p/the-economists-world-ahead-2027-cover"),
    "IL": ("Intuitive Light (Substack)", "Intuitive Light (Substack)", "개인 해석", "Personal reading", "https://intuitivelight.substack.com/p/the-economists-world-ahead-2027-decoding"),
    "MD": ("Medium · Nirav Gohel", "Medium · Nirav Gohel", "개인 해석", "Personal reading", "https://medium.com/@niravgohel2000/decoding-the-economists-2027-cover-what-the-world-ahead-might-hold-dc50cf27bb00"),
}

# 표지 요소: (요소, 공식 본문 연결, [해석(출처)], 판정)  판정 ok=본문 주제와 일치, no=연결 기사 확인 안 됨
ROWS = [
    (("단상 위 세계 지도자들(트럼프·시진핑·모디 등)", "World leaders on a podium (Trump, Xi, Modi and others)"),
     ("포스트 트럼프 시대 — 임기 후반 영향력과 후계 경쟁", "The post-Trump era — late-term influence and the succession race"),
     [(("권력은 위에, 결과는 아래 사람들이 떠안는 구도", "Power at the top, consequences absorbed at the bottom"), "CC"),
      (("'엘리트'가 아래의 혼란 위에 서 있다", "An 'elite' standing above the chaos below"), "VC"),
      (("정치인은 기술관료 체제의 하수인", "Politicians as functionaries of a technocracy"), "FF")], "ok"),
    (("붉은 'TRUMP' 타워·제트기·요트", "Red 'TRUMP' tower, jet and yacht"),
     ("트럼프의 마지막 장 — '조용히 물러나지 않는다', 1월 의회 구성 뒤 긴장된 2년", "Trump's final chapter — 'not going quietly', two tense years after Congress changes in January"),
     [(("엘리트의 부", "Elite wealth"), "VC"), (("슈퍼요트 위 엘리트", "Elites on a super-yacht"), "FF")], "ok"),
    (("악수하는 두 남자", "Two men shaking hands"), ("정상 외교·거래", "Summit diplomacy and deals"),
     [(("엘리트끼리의 밀실 거래", "Back-room elite dealmaking"), "VC")], "ok"),
    (("위성·안테나·로켓·우주인·망원경", "Satellites, antenna, rocket, astronaut, telescope"),
     ("더 싼 우주 발사 — 민간 우주산업 확대", "Cheaper space launch — private space expands"),
     [(("6G 통신망 예고", "A hint of 6G networks"), "VC"), (("정치인·우주·로켓·거래가 한 묶음인 위쪽 곡선", "The top curve bundles politicians, space, rockets and deals"), "FF")], "ok"),
    (("탱크·미사일·전투기·드론·폭발", "Tanks, missiles, warplanes, drones, explosion"),
     ("이란 전쟁 이후 — 지역·세계로 번지는 여파", "After Iran — regional and global reverberations"),
     [(("2027년 전쟁", "War in 2027"), "VC"), (("알 모양 테두리 안에서 '자라는' 분쟁 또는 봉쇄된 분쟁", "A conflict incubating, or contained, inside an egg-shaped outline"), "WP")], "ok"),
    (("사슬에 묶인 유조선·새는 송유관·불타는 석유통", "Chained oil tanker, leaking pipeline, burning oil barrel"),
     ("호르무즈 해협 봉쇄와 해운 — 연료·비료 값 영향", "The Hormuz blockade and shipping — effects on fuel and fertiliser"),
     [(("러시아 송유관 공격", "Attacks on Russian pipelines"), "VC"), (("걸프 산유국과 유가", "Gulf producers and the oil price"), "WP")], "ok"),
    (("천막과 피란민, 아이를 안은 여성", "Tents, displaced people, a woman holding a child"),
     ("전쟁 피란과 지역 파급(해설 추정)", "War displacement and regional spillover (explainer's inference)"),
     [(("기후 악화로 더 힘들어지는 대중의 삶", "Harder lives for ordinary people as the climate worsens"), "VC"), (("지역 안보 위험·피란", "Regional security risk and displacement"), "WP")], "ok"),
    (("중국 국기 아래 군중과 감시 카메라", "A crowd under the Chinese flag, watched by a camera"),
     ("대만의 위험한 순간 — '2027년까지 대만 작전 준비' 보도", "Taiwan's moment of peril — reports of orders to be ready for Taiwan operations by 2027"),
     [(("AI 감시 권위주의, 중국이 시험장", "AI-powered authoritarian surveillance, with China as the testing ground"), "VC"), (("사회신용 감시", "Social-credit surveillance"), "FF")], "ok"),
    (("크렘린 스파스카야 탑과 붉은 말을 탄 기수", "The Kremlin's Spasskaya Tower and a red horseman"),
     ("러시아의 위치(본문 제목에 러시아는 직접 없음)", "Russia's place in the world (the headlines do not name Russia)"),
     [(("전쟁과 피의 기수 = 푸틴", "A horseman of war and bloodshed resembling Putin"), "VC"), (("위기의 기수 또는 협상가, 바다의 힘", "A horseman of crisis or a negotiator; sea power"), "WP")], "no"),
    (("로봇·회로 뇌·칩·이진수, 돈가방 든 로봇과 금고", "Robot, circuit brain, chips, binary code; a robot with a money bag and a safe"),
     ("커지는 AI 반발 — 가속·위험·반발, AI 관련 차입이 시장 조정을 부를 수 있음", "The AI backlash grows — acceleration, risk and backlash; AI borrowing could trigger a market correction"),
     [(("AI가 지배하는 사회(해설: 근거 없는 추측)", "An AI-controlled society (explainer: speculation without evidence)"), "CC"),
      (("특이점·트랜스휴머니즘, 금고의 000001000 = AI 사이버 공격", "Singularity and transhumanism; 000001000 on the safe = AI cyber-attacks"), "VC"),
      (("로봇이 돈을 들고 달아난다 — 누가 진짜 주인인가", "A robot running off with the money — who is really in charge?"), "FF")], "ok"),
    (("붉은 하락 차트·지폐·포커칩·수학 기호(π Σ √)·모래시계", "Falling red chart, cash, poker chips, maths signs (π Σ √), hourglass"),
     ("채권시장 압박 — 늘어나는 부채가 여러 나라 금융 안정을 흔들 수 있음", "Bond-market pressure — rising debt could hit financial stability in several countries"),
     [(("주가 폭락 신호(잡지는 확인도 부인도 안 함)", "A stock-market crash signal (the magazine neither confirms nor denies)"), "CC"),
      (("'조작된 게임'인 금융 체계, 시간이 다 됐다", "A 'rigged game' financial system; time running out"), "VC"),
      (("뱅크런, 갠(Gann) 주기 공식, 바닥의 베팅", "A bank run, Gann-cycle formulas, bets placed at the bottom"), "WP"),
      (("달러 가치 하락", "A devalued dollar"), "FF")], "ok"),
    (("알약·주사기·연구원", "Pills, syringe, lab worker"),
     ("오젬픽 효과 — 비만치료제(GLP-1)가 바꾸는 소비", "The Ozempic effect — how GLP-1 drugs change spending"),
     [(("거대 제약사의 신체 지배", "Big Pharma's control over bodies"), "VC"), (("AI가 설계한 약", "AI-designed medicine"), "FF"),
      (("주사기 공포 해석 상당수는 9월 가짜 표지에 근거", "Many 'sinister needle' readings rely on the fake September cover"), "CSD")], "ok"),
    (("마리안 상(공화국 기념비)과 시위대, 투표함을 밟는 군화", "The Marianne statue with protesters; a boot on a ballot box"),
     ("포퓰리즘의 부상 — '르펜보다 강한 것은?' 2027 프랑스 대선", "Populism on the rise — 'What is mightier than Le Pen?' France votes in 2027"),
     [(("표가 무효가 되거나 파시즘으로 기운다", "Votes cancelled, or a fascist turn"), "VC"), (("넘어진 동상들", "Toppled statues"), "FF"),
      (("유로·날개 달린 인물 = 유럽 금융 권위", "Euro sign and winged figure = European financial authority"), "WP")], "ok"),
    (("산불·불타는 숲·온도계", "Forest fires, burning landscape, thermometer"),
     ("또다시 가장 더운 해? — 강한 엘니뇨, 폭염·가뭄·산불", "Hottest year ever, again? — a strong El Niño, heat, drought and wildfires"),
     [(("극단 기후가 곧 일상", "Extreme weather as the new normal"), "CC")], "ok"),
    (("거미줄 친 영사기·필름", "A cobwebbed film projector, film reels"),
     ("할리우드 재부팅 — 프랜차이즈 피로", "Hollywood reboots — franchise fatigue"),
     [(("연예 산업의 쇠퇴", "The entertainment industry dying out"), "VC")], "ok"),
    (("검은 수정구슬과 홀린 군중", "A black crystal ball mesmerising a crowd"),
     ("전망이라는 잡지 자신의 일을 농담한 것(해설)", "The magazine joking about its own forecasting job (explainer)"),
     [(("비밀 지식을 가졌다는 증거", "Proof of secret knowledge"), "CSD"), (("표지가 '수정구슬' 노릇을 즐긴다", "The cover enjoying its role as a 'crystal ball'"), "VC")], "ok"),
    (("피라미드·초승달·낙타 탄 사람", "Pyramids, crescent moon, a rider on a camel"),
     ("중동(이란 전쟁 파급)으로 추정 — 직접 연결 기사 확인 안 됨", "Probably the Middle East (Iran spillover) — no direct article confirmed"),
     [(("이집트 격변", "Upheaval in Egypt"), "VC"), (("걸프 에너지 생산국", "Gulf energy producers"), "WP")], "no"),
    (("깨져 새는 약병", "A broken, leaking vial"), ("연결 기사 확인 안 됨", "No linked article confirmed"),
     [(("러시아와 얽힌 생물 재난", "A bio-disaster linked to Russia"), "VC")], "no"),
    (("검은 정육면체와 컴퍼스, 붉은 불꽃", "A black cube with a compass, a red spark"), ("연결 기사 확인 안 됨", "No linked article confirmed"),
     [(("프리메이슨식 상징·새 질서, 또는 로봇 조립", "A Masonic-style motif or new order, or robotic assembly"), "WP")], "no"),
    (("전기차와 주사기", "An electric car and a syringe"), ("연결 기사 확인 안 됨", "No linked article confirmed"),
     [(("전기차 투자에 돈을 '주사'하는 부양책", "A stimulus 'injection' into EV investment"), "WP")], "no"),
    (("엑스레이 같은 머리 사진", "An X-ray-like head scan"), ("연결 기사 확인 안 됨", "No linked article confirmed"),
     [(("질병 또는 생체 인식 감시(질병 근거는 없음)", "Disease or biometric surveillance (no evidence of disease)"), "WP")], "no"),
    (("전체를 덮은 붉은색", "Red dominating the whole cover"), ("디자인 선택", "A design choice"),
     [(("긴박·공포, 의식적인 '피'의 느낌", "Urgency and panic; a ritual 'bloody' feel"), "VC"), (("2027년은 험한 해", "2027 looks rough"), "FF")], "no"),
]

V = {"ok": ("ok", "● 본문 주제와 일치", "● Matches an article theme"), "no": ("no", "○ 연결 근거 확인 안 됨", "○ No confirmed link")}

T = {
    "ko": dict(
        badge="2027 · 핵심", h="The World Ahead 2027 — 표지와 10대 전망, 모든 해석 한눈에",
        lead="이코노미스트가 2026년 11월 16일 공개한 2027년 연말 특집입니다. 편집진이 꼽은 10대 주제, 표지 그림 하나하나의 공식 연결과 온라인에 퍼진 해석을 모두 모았습니다. 해석은 개인 의견이며 일어날 일을 뜻하지 않습니다.",
        growth="세계 성장률 전망(IMF, 2026년 10월): 2026년 3.1% → 2027년 3.4%",
        h10="편집진이 꼽은 2027년 10대 주제", kr="한국 영향",
        hel="표지 그림별 — 공식 연결과 퍼진 해석 전부", th=["표지 그림", "본문 기사 연결(공식·해설)", "온라인 해석", "판정"],
        hall="표지 전체를 두고 나온 해석",
        all=[("'예측 프로그래밍' — 소수가 이미 아는 일을 표지로 미리 알린다는 주장. 해설은 증거가 없다고 봄", "CC"),
             ("위(하늘)·가운데(엘리트가 만든 혼란)·아래(지옥) 세 층 구조로 읽기", "VC"),
             ("원뿔 대 원 — 위 곡선과 아래 곡선이 맞서는 구도로 읽기", "FF"),
             ("변화의 문턱에 선 세계의 신호들로 읽기", "IL"),
             ("2027년이 어떤 해가 될지 그림별로 풀어 본 해석", "MD"),
             ("유가·환율·금리 등 시장 신호로 읽기", "WP")],
        fake="주의 — 2026년 9월에 돈 'The World in 2027' 표지(케이크·로켓·로봇·알약·주사기)는 AI로 만든 가짜입니다. 이코노미스트가 가짜라고 확인했고 AAP FactCheck가 AI 워터마크를 찾았습니다(2026년 9월 10일 보도). 이 가짜를 근거로 한 '해독' 글이 많습니다.",
        quote="편집장 톰 스탠디지: 2022년판은 그해 가장 큰 사건을 놓쳤다 — \"2021년 11월 인쇄할 때 러시아가 우크라이나를 침공할 줄 몰랐다\"(RNZ, 2023년 1월). 표지는 맞히는 도구가 아니라 그해 기사 목차입니다.",
        src="출처", more="2027 WMM 심층 분석 전체 보기 ↗", off="이코노미스트 공식 표지 보기 ↗",
        note="표지 원본 이미지는 저작권 허가 전에는 싣지 않습니다. 2026-11-29 기준 정리."),
    "en": dict(
        badge="2027 · KEY", h="The World Ahead 2027 — the cover, ten themes and every reading in one place",
        lead="The Economist's year-ahead issue for 2027, released on 16 November 2026. Here are the editors' ten themes, the official link for each picture on the cover, and the readings that spread online. Readings are personal opinions, not forecasts of what will happen.",
        growth="World growth forecast (IMF, October 2026): 3.1% in 2026 → 3.4% in 2027",
        h10="The editors' ten themes for 2027", kr="Impact on Korea",
        hel="Picture by picture — the official link and every reading that spread", th=["Cover picture", "Linked article (official or explainer)", "Online readings", "Verdict"],
        hall="Readings of the cover as a whole",
        all=[("'Predictive programming' — the claim that the cover announces what a few already know. The explainer finds no evidence", "CC"),
             ("Read as three tiers: heaven at the top, elite-made chaos in the middle, hell at the bottom", "VC"),
             ("Cone versus circle — the top and bottom curves set against each other", "FF"),
             ("Signals of a world on the edge of transformation", "IL"),
             ("A picture-by-picture guess at what 2027 might hold", "MD"),
             ("Read as market signals: oil, currencies and rates", "WP")],
        fake="Warning — the 'The World in 2027' cover that spread in September 2026 (cake, rockets, robots, pills, needles) is an AI-made fake. The Economist confirmed it was fake and AAP FactCheck found an AI watermark (reported 10 September 2026). Many 'decoding' posts are based on it.",
        quote="Editor Tom Standage: the 2022 edition missed the year's biggest event — \"We went to press in November 2021 and we didn't think Russia was going to invade Ukraine\" (RNZ, January 2023). The cover is a table of contents, not a forecasting device.",
        src="Sources", more="Full WMM analysis of 2027 ↗", off="The Economist's announcement ↗",
        note="We do not reproduce the original cover image without permission. Compiled on 29 November 2026."),
}

EN10 = {
    "01": ("Trump's term runs to January 2029, but in 2027 the succession race and clashes between the White House and Congress could make policy more volatile.", "Tariffs, certification and contract terms for exporters to America, supply-chain moves and security and investment decisions are directly affected."),
    "02": ("After the war, Middle East tensions and shipping disruption in the Strait of Hormuz can ripple into oil, gas, fertiliser, food and marine-insurance costs.", "Manage energy-import exposure together with petrochemical, logistics, fertiliser and food costs and manufacturing delivery risk."),
    "03": ("A strong El Niño on top of long-term warming raises the risk of heatwaves, drought, wildfires and floods. It does not mean 2027 must be the hottest year on record.", "Track heat and humidity, heavy rain, food-import prices, peak power demand and wildfire response separately."),
    "04": ("AI's growth is an opportunity, but heavy investment and debt, complex financing, cyber misuse and policy backlash can grow at the same time.", "Small firms using AI should measure data-leak risk, dependence on providers and contract costs, not just productivity."),
    "05": ("The French presidential election could affect French public finances, EU policy and Franco-German cooperation. A win for any candidate is a forecast, not a result.", "Firms in Europe may see regulation, tariff and certification timelines and foreign-currency funding risk change."),
    "06": ("High government debt and borrowing costs in major economies can spill into bond-market swings and higher funding costs for companies.", "Foreign rates and exchange rates link directly to Korean exporters' financing costs and funding plans."),
    "07": ("2027 is often cited as a milestone for building Chinese military capability, not as an invasion date. Strait tensions affect chips, logistics, insurance and diplomacy.", "Chips, electronics, shipping, cars and import-export supply chains can be hit quickly in a chain reaction."),
    "08": ("Wider use of obesity drugs can shift demand in pharmaceuticals, insurance, food, fashion and fitness. Anti-ageing claims should not be generalised.", "Watch spending shifts in pharma, health platforms, insurance, food and fitness, while following medical-advertising rules."),
    "09": ("Satellite launches and private low-orbit station projects are growing, but regular flights and orbital data centres in 2027 are still forecasts.", "Realistic openings exist in satellite-based disaster, environmental and logistics data and in space-component supply chains."),
    "10": ("Recycled franchises compete with low-budget creator content. Audience taste and profitability must be tested project by project.", "For K-content, live shows and creator businesses, distribution, fan retention and revenue-sharing design matter, not just lower costs."),
}


def e(s):
    return html.escape(s, quote=True)


def block(L):
    t = T[L]; i = 0 if L == "ko" else 1
    res = json.load(open(RES, encoding="utf-8"))
    css = ("<style>.w27{border:2px solid var(--gold);border-radius:16px;padding:22px;margin:24px 0;background:rgba(188,153,83,.07)}"
           ".w27 h2{margin:.35em 0 .3em}.w27 .bd{font-weight:800;color:var(--gold2);letter-spacing:.04em}"
           ".w27 .gr{color:var(--gold2);font-size:15px;margin:6px 0 16px}"
           ".w27 .t10{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin:12px 0 22px}"
           ".w27 .t10 div{background:var(--panel);border-top:2px solid var(--gold);padding:14px 16px}"
           ".w27 .t10 b{display:block;margin-bottom:4px}.w27 .t10 i{display:block;color:var(--muted);font-style:normal;font-size:13px;margin-bottom:6px}"
           ".w27 .t10 p{margin:0 0 8px;font-size:15px}.w27 .t10 small{color:var(--gold2);font-size:13px}"
           ".w27 .tw{overflow-x:auto}.w27 table td{vertical-align:top;border-top:1px solid var(--line);padding:10px 8px}.w27 table th{text-align:start;padding:8px;color:var(--gold2)}"
           ".w27 ul{margin:0;padding-inline-start:18px}.w27 li{margin:2px 0}.w27 .sx{color:var(--muted);font-size:12px;white-space:nowrap}"
           ".w27 .warn{border:1px solid var(--fake);color:var(--ink);padding:12px 14px;border-radius:10px;margin:16px 0}"
           ".w27 .q{color:var(--muted);border-inline-start:3px solid var(--gold);padding-inline-start:12px;margin:14px 0}"
           ".w27 .srcl a{margin-inline-end:12px;white-space:nowrap}</style>")
    def sx(k):
        return '<span class="sx">— <a href="%s" target="_blank" rel="noopener nofollow">%s</a></span>' % (e(S[k][4]), e(S[k][i]))
    h = [css, '<section class="w27" id="w2027" aria-label="%s">' % ("2027 표지 특집" if L == "ko" else "2027 special report") + '', '<span class="bd">%s</span>' % e(t["badge"]), "<h2>%s</h2>" % e(t["h"]),
         "<p>%s</p>" % e(t["lead"]), '<p class="gr">%s</p>' % e(t["growth"]), '<div class="warn">%s</div>' % e(t["fake"]),
         '<h3>%s</h3><div class="t10">' % e(t["h10"])]
    for it in res["items"]:
        summ, kor = (it["summary"], it["korea"]) if L == "ko" else EN10[it["id"]]
        h.append("<div><b>%s %s</b><i>%s</i><p>%s</p><small>%s · %s</small></div>" % (
            e(it["id"]), e(it["title"] if L == "ko" else it["en"]), e(it["en"]) if L == "ko" else "", e(summ), e(t["kr"]), e(kor)))
    h.append("</div><h3>%s</h3><div class=\"tw\"><table><thead><tr>%s</tr></thead><tbody>" % (e(t["hel"]), "".join("<th>%s</th>" % e(x) for x in t["th"])))
    for el, of, its, v in ROWS:
        vv = V[v]
        h.append('<tr><td><b>%s</b></td><td>%s</td><td><ul>%s</ul></td><td><span class="b %s">%s</span></td></tr>' % (
            e(el[i]), e(of[i]), "".join("<li>%s %s</li>" % (e(x[0][i]), sx(x[1])) for x in its), vv[0], e(vv[1 + i])))
    h.append("</tbody></table></div><h3>%s</h3><ul>%s</ul>" % (e(t["hall"]), "".join(
        "<li>%s %s</li>" % (e(x if L == "ko" else y), sx(k)) for (x, k), (y, _) in zip(T["ko"]["all"], T["en"]["all"]))))
    h.append('<p class="q">%s</p>' % e(t["quote"]))
    h.append('<p class="srcl"><b>%s</b> · %s</p>' % (e(t["src"]), " ".join(
        '<a href="%s" target="_blank" rel="noopener nofollow">%s</a>' % (e(v[4]), e(v[i])) for v in S.values())))
    h.append('<p><a href="%s" style="font-weight:800;text-decoration:underline">%s</a> · <a href="%s" target="_blank" rel="noopener noreferrer">%s</a></p><small>%s</small></section>' % (
        "/ko/world-ahead-2027/", e(t["more"]), OFFICIAL, e(t["off"]), e(t["note"])))
    return "".join(h)


def main():
    p = os.path.join(SIG, "index.html")
    s = open(p, encoding="utf-8").read()
    a, b = "<!-- WMM_WORLD_AHEAD_2027_START -->", "<!-- WMM_WORLD_AHEAD_2027_END -->"
    i, j = s.index(a) + len(a), s.index(b)
    s = s[:i] + block("ko") + s[j:]
    open(p, "w", encoding="utf-8").write(s)
    open(os.path.join(SIG, "w2027.en.html"), "w", encoding="utf-8").write(block("en"))
    print("w2027: ko + en written")


if __name__ == "__main__":
    main()
