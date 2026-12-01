# GOV RADAR — cyber page data (2026-11-15). Each text is (ko, en).
# v: verdict  atk = confirmed intrusion/attack · susp = suspected / under investigation · no = outage or accident, not an attack · vuln = vulnerability disclosure
UPDATED = "2026-12-01"

TYPES = [
 ("ransom", ("랜섬웨어", "Ransomware"), ("데이터를 암호화하거나 빼낸 뒤 돈을 요구합니다. 요즘은 먼저 빼내고 협박하는 '이중 갈취'가 많습니다.", "Encrypts or steals data and demands payment. Today it is often 'double extortion': steal first, then threaten to publish."),
  ("병원·공장·행정 업무 중단, 고객정보 공개 협박", "Hospitals, factories and public services halted; threats to publish customer data"),
  ("美 퀸즈 공공도서관(2026.11) · 日 클라우드 사업자(고객 495곳 장애, 2026.10) · 아사히맥주 생산 중단(2025.9) · 콜로니얼 파이프라인(2021.5)", "Queens Public Library (Nov 2026) · Japanese cloud provider, 495 clients down (Oct 2026) · Asahi brewing halt (Sep 2025) · Colonial Pipeline (May 2021)")),
 ("ddos", ("디도스 (DDoS)", "DDoS"), ("수많은 기기로 한 서버에 접속 요청을 쏟아부어 서비스를 멈추게 합니다.", "Floods a server with traffic from many devices until the service stops."),
  ("은행·결제·전자정부 사이트 접속 불가", "Banking, payment and e-government sites unreachable"),
  ("국내 디도스 신고 2026년 상반기 373건, 전년보다 56.7% 증가(과기정통부·KISA) · 7.7 디도스(2009)", "Korea: 373 DDoS reports in H1 2026, up 56.7% (MSIT/KISA) · 7.7 DDoS (2009)")),
 ("malware", ("악성코드", "Malware"), ("악성 프로그램을 심어 기기·서버를 조종하거나 정보를 빼냅니다. 웹셸(서버 뒷문)도 여기에 속합니다.", "Malicious software that takes over devices or servers or steals data, including web shells (server back doors)."),
  ("정보 유출, 서버 장악, 추가 공격의 발판", "Data theft, server takeover, a foothold for further attacks"),
  ("PHP 취약점 악용 서버 공격 캠페인 — 10개국 216개 서버 표적, 한국 30곳(2026.11 보고)", "PHP flaw campaign targeting 216 servers in 10 countries, 30 in Korea (reported Nov 2026)")),
 ("phish", ("피싱·사회공학", "Phishing & social engineering"), ("가짜 메일·문자·채용 공고 등으로 사람을 속여 계정과 권한을 빼앗습니다.", "Tricks people with fake emails, texts or job offers to hand over accounts and access."),
  ("은행 계정·기업 시스템·가상자산 지갑 침해", "Bank accounts, corporate systems and crypto wallets compromised"),
  ("가짜 이력서·포트폴리오 사이트로 한국 기관 3곳 표적(2026.10, 카스퍼스키) · 바이낸스 탈취에 사회공학 사용(2026.10)", "Fake résumé sites used against 3 Korean organisations (Oct 2026, Kaspersky) · social engineering in the Binance theft (Oct 2026)")),
 ("supply", ("공급망 공격", "Supply-chain attack"), ("협력업체·외주 서비스·소프트웨어 업데이트를 거쳐 여러 회사에 한꺼번에 침투합니다.", "Gets into many companies at once through a supplier, outsourced service or software update."),
  ("한 곳이 뚫리면 고객사 수십~수천 곳이 동시에 피해", "One breach hits dozens to thousands of client companies"),
  ("고객상담 외주업체 메타엠 경유 22개 금융·게임사(2026.11) · cPGuard 업데이트 경유 약 2,950개 서버(2026.11) · npm 패키지 1,300여 개 버전 오염(2026.8) · 솔라윈즈(2020)", "Via call-centre contractor MetaM, 22 finance and gaming firms (Nov 2026) · ~2,950 servers via a cPGuard update (Nov 2026) · 1,300+ npm package versions poisoned (Aug 2026) · SolarWinds (2020)")),
 ("ics", ("산업제어시스템 (ICS·SCADA)", "Industrial control systems (ICS/SCADA)"), ("정수장·냉장설비·발전소 같은 물리 설비의 제어 신호와 설정값을 바꿉니다.", "Changes the control signals and set-points of physical equipment such as water plants, refrigeration and power stations."),
  ("식수 오염 위험, 식품 폐기, 의약품·혈액 손상 위험, 정전", "Risk to drinking water, food waste, damage to medicines and blood, power cuts"),
  ("유럽 슈퍼마켓 냉장설비(2026.10~11) · 프랑스 혈장 냉동고 설정 110°C 시도(2026.11) · 美 올즈마 정수장(2021) · 우크라이나 전력망(2015)", "European supermarket refrigeration (Oct–Nov 2026) · French plasma freezers set to 110°C (Nov 2026) · Oldsmar water plant (2021) · Ukrainian grid (2015)")),
 ("ot", ("운영기술 공격 (OT)", "Operational-technology attack (OT)"), ("공장·물류·항만·선박을 실제로 움직이는 운영 시스템을 마비시킵니다.", "Disables the systems that actually run factories, logistics, ports and ships."),
  ("생산 라인·항만·선박 운항 중단", "Production lines, ports and shipping stopped"),
  ("재규어랜드로버 공장 약 5주 생산 중단(2025.9) · 머스크 등 낫페트야 피해(2017) · LNG 운반선 제어 시스템 이상, 사이버공격 의심(2026.9, 조사 중)", "Jaguar Land Rover plants halted ~5 weeks (Sep 2025) · Maersk and others hit by NotPetya (2017) · LNG carrier control-system fault, cyberattack suspected (Sep 2026, under investigation)")),
 ("wallet", ("계정·전자지갑 탈취", "Account & wallet theft"), ("로그인·서명·거래 승인 절차를 장악해 돈과 가상자산을 빼냅니다.", "Takes over log-in, signing or approval steps to move money and crypto out."),
  ("가상자산·금융자산 유출", "Loss of crypto and financial assets"),
  ("바이낸스 약 63억 달러(2026.10, FBI 북한 연계 지목) · 바이비트 약 15억 달러(2025.2) · 국내 거래소 핫월렛 약 1억 원(2026.10)", "Binance ~$6.3bn (Oct 2026, FBI: North Korea-linked) · Bybit ~$1.5bn (Feb 2025) · Korean exchange hot wallet ~₩100m (Oct 2026)")),
 ("wiper", ("데이터 파괴형 (와이퍼)", "Wiper (destructive)"), ("돈이 목적이 아니라 데이터를 지우고 시스템을 되살리기 어렵게 망가뜨립니다.", "Not about money: deletes data and wrecks systems so they are hard to restore."),
  ("행정·운영 기록 상실, 장기간 복구", "Loss of records, long recovery"),
  ("러시아 호스팅 업체 클라우드 데이터 삭제, 서버 1,000대 이상 수작업 점검(2026.11) · 의료기기 업체 기기 원격 삭제 보도(2026.3) · 낫페트야(2017)", "Russian host's cloud data wiped, 1,000+ servers checked by hand (Nov 2026) · medical-device maker's devices wiped (Mar 2026) · NotPetya (2017)")),
 ("gnss", ("항법·경보 신호 교란", "Navigation & alert spoofing"), ("GPS 신호를 방해·위조하거나 비상경보 앱을 장악해 가짜 경보를 보냅니다.", "Jams or fakes GPS signals, or takes over alert apps to send false warnings."),
  ("선박·항공 위치 오류, 시민 공포·혼란", "Ship and aircraft position errors; public fear and confusion"),
  ("우크라이나 공습경보 앱으로 키이우에 가짜 방사능·화학 경보 발송(2026.11) · 위성통신 KA-SAT 마비, 유럽 풍력발전기 원격감시 중단(2022.2)", "Ukraine's air-alert app used to send fake radiation and chemical alerts in Kyiv (Nov 2026) · KA-SAT satellite outage cut remote monitoring of European wind turbines (Feb 2022)")),
 ("api", ("외부 접점·API 침해", "Exposed APIs & side doors"), ("핵심 시스템이 아니라 조회 서비스·관리도구·외주 SaaS·방치된 파일 같은 바깥 접점을 노립니다.", "Goes after the side doors — lookup services, admin tools, outsourced SaaS, forgotten files — rather than the core system."),
  ("대량 개인정보 유출, 내부망 진입", "Mass data leaks, entry into internal networks"),
  ("국내 금융사 16곳 약 10만 건 유출(2026.10 기준) · 일본 회원정보 API 부정 이용 최대 약 2,252만 건(2026.10)", "16 Korean financial firms, ~100,000 records (as of Oct 2026) · Japanese member-lookup API abused, up to ~22.5m records (Oct 2026)")),
 ("ai", ("AI 악용 공격", "AI-assisted attacks"), ("AI로 취약점 탐색·공격 코드 작성·침투를 자동화해 속도와 규모를 키웁니다.", "Uses AI to automate vulnerability scanning, exploit writing and intrusion at greater speed and scale."),
  ("짧은 시간에 수십~수백 곳 동시 공격", "Dozens to hundreds of targets at once"),
  ("AI 자동화 도구로 국내 약 90곳에서 820만여 건 탈취한 조직 검거(2026.10) · AI 에이전트로 웹사이트 100곳 이상 침해 보고(2026.10)", "Group using AI tooling arrested after stealing 8.2m+ records from ~90 Korean firms (Oct 2026) · AI agents reported to breach 100+ websites (Oct 2026)")),
]

# Recent incidents. (date, region, iso_list, verdict, type, title(ko,en), what(ko,en), judge(ko,en), src_idx_list)
REC = [
 ("2026-11-28", ("한국", "Korea"), ["KR"], "atk", "api",
  ("인터넷우체국 해킹 — 고객 개인정보 11만여 건 이상 유출", "Korea Post online service hacked — 110,000+ customer records"),
  ("우정사업본부가 11월 25일 오전 유출 정황을 파악하고 28일 발표. 11월 17~24일 모바일 '배송지 변경' 서비스를 통해 배송 중 등기 고객의 이름·주소·전화번호가 조회됨. 하루치 분석만으로 약 113,855명(법인 포함), 전체 규모는 추가 집계 중.", "Korea Post detected signs of a leak on the morning of 25 Nov and announced it on 28 Nov. Between 17 and 24 Nov the mobile 'change delivery address' service was abused to view names, addresses and phone numbers of customers with registered mail in transit. About 113,855 people (incl. businesses) from one day of logs; the full count is still being tallied."),
  ("실제 침해(우정사업본부·과기정통부 확인). 전체 피해 규모와 공격 주체는 조사 중.", "Confirmed breach (Korea Post and Ministry of Science and ICT). Full scale and attacker under investigation."), [28, 29]),
 ("2026-11-28", ("한국", "Korea"), ["KR"], "atk", "",
  ("다나와 해킹 — 회원정보 유출, 서비스 사흘 넘게 중단", "Danawa hacked — member data leaked, service down for 3+ days"),
  ("가격비교 사이트 다나와가 11월 25일 외부의 불법 접근으로 침해사고가 발생했다고 28일 사과문으로 발표. 이름·아이디·휴대전화번호 등 일부 회원 정보 유출 확인, 비밀번호·결제정보는 유출되지 않은 것으로 파악. 26일 새벽부터 서비스 중단, 안전이 확인된 서버부터 순차 재개.", "Price-comparison site Danawa said in an apology on 28 Nov that unauthorised external access occurred on 25 Nov. Some members' names, IDs and mobile numbers were leaked; passwords and payment data were not. Service halted from early 26 Nov and is being restored server by server."),
  ("실제 침해(다나와 공식 사과문). 유출 규모는 공개되지 않음.", "Confirmed breach (Danawa's official notice). Number affected not disclosed."), [30]),
 ("2026-11-19", ("EU 집행위원회(벨기에)", "European Commission (Belgium)"), ["BE"], "atk", "",
  ("EU 집행위원회, AI 도구를 쓴 사이버 공격 확인 — 인사·의료비 시스템 중단", "European Commission confirms AI-assisted cyberattack — HR and medical-claims systems taken offline"),
  ("10월 22일 탐지·26일 확인, 11월 19일 대변인이 공개 확인. 인사 시스템(Sysper)과 의료비 청구 시스템 등 내부 앱을 예방 차원에서 차단했다가 대부분 복구. 대변인은 공개된 AI 도구를 쓴 공격이라고 설명.", "Detected on 22 Oct and confirmed on 26 Oct; the spokesperson confirmed it publicly on 19 Nov. Internal apps including the HR system (Sysper) and medical-claims system were taken offline as a precaution and mostly restored. The spokesperson described it as a campaign using a publicly available AI tool."),
  ("실제 공격(집행위 확인). 발표 시점까지 직원 전체 개인정보 유출 증거는 없음, 배후·몸값 요구는 밝혀지지 않음.", "Confirmed attack (Commission). No evidence of a staff-wide data breach at the time; attacker and any ransom not disclosed."), [31, 32]),
 ("2026-11-22", ("한국", "Korea"), ["KR"], "atk", "",
  ("한전 '한전ON'·전자조달시스템 침입 — 개인정보 약 152만 건", "KEPCO's 'KEPCO ON' and e-procurement systems breached — about 1.52 million records"),
  ("한전이 11월 20일 무단 접근을 파악하고 22일 발표. 한전ON 이용자 65만여 명(주민번호·요금 납부 계좌·카드번호 등 12개 항목)과 전자조달시스템 이용자 약 87만 명(기업 대표자 등록번호, 직원 이름·사번 등)이 대상. 외부 접속 차단, 일부 서비스 중단, 경찰 수사 의뢰, 국정원 등과 합동 조사 중.", "KEPCO detected unauthorised access on 20 Nov and announced it on 22 Nov. About 650,000 KEPCO ON users (12 fields incl. resident numbers and payment account/card numbers) and about 870,000 e-procurement users (company representatives' registration numbers, staff names and IDs) affected. External access blocked, some services suspended, police and a joint NIS-led investigation under way."),
  ("실제 침해(한전 발표). 공격 주체는 아직 밝혀지지 않음. 2차 피해는 현재까지 확인되지 않음.", "Confirmed breach (KEPCO statement). Attacker not yet identified; no secondary harm confirmed so far."), [26, 27]),
 ("2026-11-15", ("한국 외 10개국", "Korea + 9 countries"), ["KR","US","JP","IN"], "susp", "malware",
  ("북한 연계 추정 조직, PHP 취약점으로 서버 216곳 표적", "Suspected North Korea-linked group targets 216 servers via PHP flaw"),
  ("보안업체 사이퍼마 보고서: 패치 안 된 웹서버를 노려 웹셸 설치를 시도. 표적은 미국 49·일본 47·인도 31·한국 30곳(정부·금융·통신·물류·제조). 공격자는 표적을 581곳으로 늘렸다고 주장.", "Cipherma report: unpatched web servers targeted for web shells. Targets: US 49, Japan 47, India 31, Korea 30 (government, finance, telecom, logistics, manufacturing). Attackers claim 581 targets."),
  ("배후는 보안업체 평가이며 정부 확인 전. 한국 내 침투 성공 여부도 확인 중.", "Attribution is the vendor's assessment, not official; success inside Korea unconfirmed."), [1]),
 ("2026-11-12", ("한국", "Korea"), ["KR"], "atk", "supply",
  ("고객상담 외주업체 해킹 — 금융·게임사 22곳 고객정보", "Call-centre contractor hacked — 22 finance and gaming firms"),
  ("금융·게임사 200여 곳의 상담을 맡는 메타엠이 11월 12일 무단 접근을 탐지해 KISA에 신고. 고객사 22곳 영향, 가상자산거래소 코인원 고객의 이름·전화번호·주민등록번호·계좌번호·비밀번호 유출 가능성.", "MetaM, which runs customer service for 200+ firms, detected unauthorised access on 12 Nov and reported it to KISA. 22 clients affected, including exchange Coinone: names, phone, resident numbers, account numbers and passwords possibly exposed."),
  ("실제 침해. 코인원 자체 거래·지갑 시스템 침입은 확인되지 않음.", "Confirmed breach. No intrusion into Coinone's own trading or wallet systems found."), [1, 2]),
 ("2026-11-14", ("한국", "Korea"), ["KR"], "atk", "api",
  ("노란우산·대학·지역화폐 플랫폼 개인정보 유출 신고", "Leaks reported at a small-business fund, a university and a local-currency platform"),
  ("중소기업중앙회 노란우산(가입자 약 192만 명) 사이트 유출 가능성 공지, 인제대 학생·교직원 24,011건, 한국조폐공사 지역화폐 플랫폼 약 3,000명.", "Yellow Umbrella fund (~1.92m members) warned of a possible leak; Inje University 24,011 records; Korea Minting's local-currency platform ~3,000 users."),
  ("실제 유출 신고. 위 서버 공격 캠페인과의 연관은 확인되지 않음.", "Reported leaks; no confirmed link to the server campaign above."), [1]),
 ("2026-10-24", ("한국 가상자산거래소", "Korean crypto exchanges"), ["KR"], "atk", "wallet",
  ("국내 거래소 5곳 연쇄 사고", "Five Korean crypto exchanges hit"),
  ("프라뱅 핫월렛 약 1억 원 탈취(10.24) · 빗썸 사내 모바일 그룹웨어 침해로 고객 844명·임직원 715명 정보 유출(10.27) · 플라이빗 그룹웨어 경유 고객 40명(11.1) · 고팍스 비정상 접근과 해킹 협박, 매매·입출금 중단(11.6) · 코인원 외주업체 경유(11.12).", "Prabang hot wallet ~₩100m (24 Oct) · Bithumb mobile groupware breach, 844 customers and 715 staff (27 Oct) · Flybit, 40 customers via groupware (1 Nov) · Gopax abnormal access and extortion, trading halted (6 Nov) · Coinone via contractor (12 Nov)."),
  ("실제 침해. 협박에 따른 자산 탈취는 확인되지 않음(고팍스).", "Confirmed breaches; no asset theft from the Gopax extortion confirmed."), [3]),
 ("2026-10-14", ("한국 금융권", "Korean financial sector"), ["KR"], "atk", "api",
  ("금융권 연쇄 침해 — 16곳 약 10만 건", "Chain of breaches in Korean finance — 16 firms, ~100,000 records"),
  ("9월 말 시중은행부터 시작. 대출모집인 조회 서비스 인증 우회로 약 2만 5천 명, 직원용 영업지원시스템 침입 등. 금융당국이 555곳을 긴급 점검해 130곳이 보안패치 미적용·관제 미구축 등 미흡 보고. 공격에 AI 자율 침투 도구 흔적.", "Began with a commercial bank in late September. ~25,000 people via an authentication bypass in a loan-broker lookup service, plus intrusion into a staff sales system. Regulators checked 555 firms; 130 reported gaps such as missing patches and no 24-hour monitoring. Traces of an AI intrusion tool."),
  ("실제 침해. 공격자 신원·국적은 확정되지 않음.", "Confirmed breaches; attacker not identified."), [4]),
 ("2026-10", ("한국", "Korea"), ["KR"], "atk", "ai",
  ("AI 자동화 해킹 조직 검거 — 약 90곳 820만여 건", "AI-assisted hacking ring arrested — ~90 firms, 8.2m+ records"),
  ("AI 침투 도구와 AI 코딩 에이전트를 결합해 8월 말부터 44일간 60곳을 공격, 국내 업체 약 90곳에서 개인정보 등 820만여 건을 빼냄. 같은 시기 커피 프랜차이즈 약 276만 건(클라우드에 방치된 임시 파일), 교육청 6곳 학습용 계정 약 11만 개 피해도 보고.", "Combined an AI intrusion tool with an AI coding agent; attacked 60 firms over 44 days from late August and stole 8.2m+ records from ~90 companies. Also reported: a coffee chain (~2.76m records from a forgotten cloud file) and ~110,000 school learning accounts."),
  ("실제 침해. 금융권 사건과의 직접 연관은 확인되지 않음.", "Confirmed; no direct link to the finance-sector breaches."), [4]),
 ("2026-10-21", ("한국", "Korea"), ["KR"], "atk", "phish",
  ("라자루스, 가짜 이력서 사이트로 한국 기관 3곳 표적", "Lazarus targets 3 Korean organisations with fake résumé sites"),
  ("카스퍼스키 발표: 2025년 7월부터 표적형 피싱·가짜 이력서·포트폴리오 사이트와 국내 보안 프로그램(CrossWeb EX) 악용. 새 악성코드는 양자내성 암호까지 사용.", "Kaspersky: since July 2025, spear-phishing, fake résumé and portfolio sites and abuse of CrossWeb EX; the new malware even uses post-quantum encryption."),
  ("실제 첩보 공격(보안업체 귀속).", "Confirmed espionage (vendor attribution)."), [5]),
 ("2026-10-29", ("세계 (가상자산)", "Global (crypto)"), ["KP"], "atk", "wallet",
  ("바이낸스 약 63억 달러 탈취 — 역대 최대", "Binance loses ~$6.3bn — largest crypto theft on record"),
  ("내부 지갑 서명·거래 승인 시스템을 사회공학·악성코드로 침해. 바이낸스는 출금 제한·일부 자산 동결 후 손실을 충당하겠다고 발표. FBI가 10월 31일 북한 연계 TraderTraitor 조직을 지목.", "Internal wallet-signing and approval systems compromised with social engineering and malware. Binance limited withdrawals, froze some assets and said it would cover losses. On 31 Oct the FBI named North Korea-linked TraderTraitor."),
  ("실제 해킹. FBI 공식 귀속.", "Confirmed; FBI attribution."), [6, 7]),
 ("2026-10-11", ("유럽 7개국", "Europe (7 countries)"), ["FR","BE","NL","IE","LU","SE"], "atk", "ics",
  ("슈퍼마켓 냉장·냉동설비 해킹 — 식품 대량 폐기", "Supermarket fridges and freezers hacked — food thrown away"),
  ("인터넷에 노출된 냉장 제어장치에 접속해 온도·제상 설정을 바꿈. 프랑스 약 700개 매장(10.11~12), 벨기에 Delhaize 약 40곳·Carrefour 약 15곳, 네덜란드 정육점 등 17곳 이상, 아일랜드 SuperValu 약 13곳, 룩셈부르크, 스웨덴(온도 50°C로 설정 사례). 독일 BSI가 11월 13일 산업용 냉각 시스템 경고.", "Attackers reached internet-exposed refrigeration controllers and changed temperature and defrost settings. France ~700 stores (11–12 Oct), Belgium ~40 Delhaize and ~15 Carrefour, Netherlands 17+ butchers and shops, Ireland ~13 SuperValu, Luxembourg, Sweden (set to 50°C). Germany's BSI warned on 13 Nov."),
  ("실제 산업제어시스템 침해. AI 사용 증거는 없음.", "Confirmed ICS intrusion; no evidence AI was used."), [8, 9]),
 ("2026-11", ("프랑스", "France"), ["FR"], "atk", "ics",
  ("혈액기관 혈장 냉동고 3곳 — 설정 110°C로 조작 시도", "Blood service plasma freezers at 3 sites — set-point pushed to 110°C"),
  ("프랑스 혈액기관(EFS) 혈장 보관시설 세 곳의 냉각장치 온도·제상 설정을 극단적으로 바꾸려 함. 온도 경보로 담당자가 바로 조치.", "Attackers tried to change temperature and defrost settings on cooling units at three EFS plasma sites; temperature alarms let staff act at once."),
  ("실제 침해. 110°C는 입력된 설정값이며 혈장이 가열된 것은 아님. 혈장·검체 손상과 건강 피해 없음.", "Confirmed. 110°C was the entered set-point, not an actual temperature; no product or health damage."), [10]),
 ("2026-11-01", ("러시아", "Russia"), ["RU"], "atk", "wiper",
  ("호스팅 업체 Beget 클라우드 데이터 삭제", "Hosting firm Beget's cloud data wiped"),
  ("파괴형 공격으로 클라우드 인프라 데이터가 지워져 수백 개 웹사이트와 일부 공공 서비스 중단. 서버 1,000대 이상을 수작업 점검, 일부 백업도 파괴.", "Destructive attack wiped cloud data, taking down hundreds of websites and some public services; 1,000+ servers checked by hand; some backups destroyed."),
  ("실제 침해. 배후 미발표.", "Confirmed; no attribution announced."), [11]),
 ("2026-11-02", ("세계", "Global"), [], "atk", "supply",
  ("보안 프로그램 업데이트에 악성코드 — 서버 약 2,950대", "Malicious update in a security tool — ~2,950 servers"),
  ("리눅스 보안도구 cPGuard 개발사 OPSSHIELD의 계정이 탈취돼 악성 업데이트 배포. 서버에 뒷문을 설치하고 비밀번호 해시·인증정보 수집.", "Stolen credentials at OPSSHIELD, maker of the Linux tool cPGuard, were used to push a malicious update that installed a back door and harvested password hashes and credentials."),
  ("실제 공급망 공격.", "Confirmed supply-chain attack."), [11]),
 ("2026-11", ("우크라이나·러시아", "Ukraine & Russia"), ["UA","RU"], "atk", "gnss",
  ("공습경보 앱 장악 — 키이우에 가짜 방사능·화학 경보", "Air-alert app hijacked — fake radiation and chemical alerts in Kyiv"),
  ("수백만 명이 쓰는 우크라이나 경보 앱으로 가짜 방사능·화학·군사 경보 발송, 개발사가 알림을 일시 중단. 러시아 비상경보 앱도 별도 공격.", "Ukraine's alert app, used by millions, sent fake radiation, chemical and military alerts; developers paused notifications. Russia's emergency-alert app was attacked separately."),
  ("실제 침해. 두 나라 모두 핵심 경보체계는 정상 작동.", "Confirmed; both countries say core warning systems kept working."), [11]),
 ("2026-11", ("미국", "United States"), ["US"], "atk", "ransom",
  ("뉴욕 퀸즈 공공도서관 랜섬웨어", "Ransomware at Queens Public Library, New York"),
  ("시스템 암호화로 공용 PC·와이파이·대출 장비·앱 중단. 66개 지점은 문을 열고 운영.", "Encrypted systems took down public PCs, Wi-Fi, checkout and the app; all 66 branches stayed open."),
  ("실제 침해.", "Confirmed."), [11]),
 ("2026-10-06", ("일본", "Japan"), ["JP"], "atk", "api",
  ("일본 개인정보 유출 공표 119건 — 클라우드 랜섬웨어로 고객사 495곳 장애", "Japan: 119 data-leak disclosures — cloud ransomware hits 495 clients"),
  ("10월 6일까지 웹 시스템 유출 공표 119건(7월 이후 81건). 소프트웨어 판매사 회원정보 최대 약 2,252만 건, 대형 할인점 최대 약 173만 명, 백화점 그룹 약 126만 건, 클라우드 사업자 랜섬웨어로 지자체·기업 495곳 장애.", "119 web-system leak disclosures to 6 Oct (81 since July): a software retailer up to ~22.5m records, a discount chain up to ~1.73m, a department-store group ~1.26m, and cloud ransomware disrupting 495 municipal and corporate clients."),
  ("실제 침해.", "Confirmed."), [4, 12]),
 ("2026-10-15", ("세계 (개발자)", "Global (developers)"), [], "atk", "supply",
  ("10월 소프트웨어 공급망 공격 연쇄", "A run of software supply-chain attacks in October"),
  ("AI 연동 라이브러리 LiteLLM 악성 버전(1.107.0), 워드프레스 Rank Math PRO 악성 패키지(10.15~16), OVHcloud CLI 배포 파일 바꿔치기(10.19), 클라우드 백업 업체 키 악용 Microsoft 365 고객 침해 등.", "Poisoned LiteLLM 1.107.0, malicious Rank Math PRO packages (15–16 Oct), hijacked OVHcloud CLI releases (19 Oct), and a backup vendor's key abused to reach Microsoft 365 customers."),
  ("실제 침해. 해당 버전을 받은 곳은 인증정보를 모두 교체해야 함.", "Confirmed; anyone who installed them should rotate all credentials."), [13]),
 ("2026-10-21", ("세계", "Global"), [], "vuln", "malware",
  ("PHP 핵심 엔진 원격코드실행 취약점 공개", "Remote-code-execution flaws in PHP's core disclosed"),
  ("인증 없이 서버 코드 실행이 가능한 취약점(CVE-2026-109618·109619). 정부·학교·병원 사이트가 예방 차원에서 닫히기도 함. 11월 서버 공격 캠페인이 이 계열 취약점을 악용.", "Unauthenticated code execution (CVE-2026-109618/109619). Some government, school and hospital sites shut as a precaution; the November server campaign exploits this class of flaw."),
  ("취약점. 즉시 패치 필요.", "Vulnerability; patch now."), [13]),
 ("2026-09", ("한국 선사 선박", "Korean-owned ship"), ["KR","IT","US"], "susp", "ot",
  ("LNG 운반선 제어·화물감시 시스템 이상", "LNG carrier's control and cargo-monitoring systems fail"),
  ("에이치라인해운 소유 LNG선 Vivit Africa LNG가 미국 루이지애나에서 이탈리아로 가던 중 일부 제어·화물감시 시스템 접근 문제 발생, 이탈리아 인근에 머물다 하역을 포기하고 회항. 한 달 새 세 번째 선박 사이버 의심 사례이며(8월 말 미국 연안 유조선 2척은 해안경비대·FBI가 승선 조사), 미국 당국이 전 세계 선박 약 20척을 감시 중이라는 보도.", "H-Line Shipping's Vivit Africa LNG, sailing from Louisiana to Italy, lost access to some control and cargo-monitoring systems, waited off Italy and abandoned its discharge. It was the third suspected ship cyber incident in a month (the Coast Guard and FBI boarded two tankers off the US coast in late August); US authorities were reported to be watching about 20 ships."),
  ("선원이 사이버공격을 의심, 원인 조사 중.", "Crew suspected a cyberattack; under investigation."), [14]),
 # --- not attacks ---
 ("2026-11-13", ("미국", "United States"), ["US"], "no", "",
  ("미국 전국 항공기 지상 대기(ground stop)", "US nationwide ground stop"),
  ("항공교통관제센터 사이 통신·레이더 장애로 FAA가 전국 출발 중지. 약 7,000편 지연·결항(FlightAware), 수백 편 회항. 새 통신장비 연결 과정의 과부하가 거론됨.", "Frequency and radar outages between control centres led the FAA to stop departures nationwide; ~7,000 flights delayed or cancelled (FlightAware), hundreds diverted. Overload during new network-equipment work was cited."),
  ("공격 아님(현재까지). 국토안보부: '위협이나 공격 징후 없음, 통신 장애'.", "Not an attack so far. DHS: 'no indication of a threat or attack — a telecommunications outage'."), [15, 16]),
 ("2026-11-12", ("세계", "Global"), ["US","GB"], "no", "",
  ("마이크로소프트 365 장애 — Outlook·Teams", "Microsoft 365 outage — Outlook and Teams"),
  ("여러 나라 기업·정부기관의 메일·화상회의 차질. 영국 NHS·경찰 등도 영향. 일부 기업은 전화·팩스로 대체.", "Email and video meetings disrupted for companies and governments in many countries, including the UK's NHS and police; some firms fell back to phone and fax."),
  ("공격 아님. 서버·인프라 문제, 악성 공격 확인 안 됨. 교훈: 한 업체 의존 위험.", "Not an attack: server and infrastructure problems. Lesson: single-vendor dependence."), [17]),
 ("2026-11-03", ("한국", "Korea"), ["KR"], "no", "",
  ("인천공항 출국 시스템 장애 3회 (10.30·11.3·11.6)", "Incheon Airport departure systems fail three times (30 Oct, 3 Nov, 6 Nov)"),
  ("10.30 항공사 네트워크 장비 장애로 체크인·발권 차질(일부 수기 수속), 11.3 법무부 출국승객 심사·탑승자 사전확인 시스템 장애로 출발 지연, 11.6 여객정보 검증 장애.", "30 Oct: airline network equipment failure, some manual check-in; 3 Nov: Justice Ministry departure-screening and pre-check system failure, departures delayed; 6 Nov: passenger-data validation fault."),
  ("공격 아님. 장비·시스템 오류(저장장치 교체 후 과부하 등). 공항 측도 해킹 가능성 낮다고 설명.", "Not an attack: equipment and system errors (overload after storage replacement); airport says hacking unlikely."), [18, 19]),
 ("2026-11-06", ("일본", "Japan"), ["JP"], "no", "",
  ("신용금고 128곳 ATM·창구 거래 장애", "128 shinkin banks: ATM and counter outage"),
  ("공동 전산망 장비 고장으로 ATM 입출금·송금 제한, 같은 날 저녁 복구.", "Shared-system hardware failure limited ATM withdrawals and transfers; restored the same evening."),
  ("공격 아님. 운영기관이 사이버공격 아니라고 발표.", "Not an attack: operator says hardware failure."), [20]),
 ("2026-11-03", ("파라과이", "Paraguay"), ["PY"], "no", "",
  ("디지털은행 Ueno 정리 — 약 290만 명 계좌 묶임, 대통령 탄핵", "Digital bank Ueno resolved — ~2.9m accounts frozen, president impeached"),
  ("중앙은행이 지급능력 미달로 정리 절차 개시, 성인 약 60%의 계좌 이용 제한. 정치 위기로 이어짐.", "The central bank put Ueno into resolution for insolvency; accounts of ~60% of adults restricted; a political crisis followed."),
  ("공격 아님. 은행 건전성 위기. 교훈: 한 금융기관 집중 위험.", "Not an attack: a solvency crisis. Lesson: concentration in one bank."), [21]),
 ("2026-11-01", ("미국", "United States"), ["US"], "no", "",
  ("플로리다 Learjet 60 추락 — 9명 사망", "Learjet 60 crash in Florida — 9 dead"),
  ("텍사스 오스틴에서 바하마로 가던 개인용 제트기가 팜비치카운티에 추락. 조종사가 결빙·난기류·급강하 보고.", "A private jet from Austin to the Bahamas crashed in Palm Beach County after the pilot reported icing, turbulence and a rapid descent."),
  ("해킹 증거 없음. FAA·NTSB 사고 조사 중.", "No evidence of hacking; FAA/NTSB investigating."), [22]),
 ("2026-11-13", ("미국", "United States"), ["US"], "no", "",
  ("뉴올리언스 유조선–유람선 충돌", "Tanker hits riverboat in New Orleans"),
  ("미시시피강에서 유조선 Atlantic Asphalt가 계류 중이던 유람선 American Heritage를 들이받음. 승객 약 190명 전원 구조, 부상자 다수.", "On the Mississippi the tanker Atlantic Asphalt struck the moored riverboat American Heritage; ~190 aboard all rescued, several injured."),
  ("테러 징후 없음(해안경비대). 조향 문제 조사 중. 조향 불능과 해킹은 같은 말이 아님.", "No sign of terrorism (Coast Guard); steering failure under investigation."), [23]),
]

# Notable earlier incidents (date, region(ko,en), verdict, type, title(ko,en), note(ko,en))
HIST = [
 ("2025-09-29", ("일본", "Japan"), "atk", "ransom", ("아사히그룹 랜섬웨어 — 맥주 생산·출하 중단", "Asahi ransomware — brewing and shipping halted"), ("주문·출하 시스템 마비로 공장 가동 차질, 수기 주문으로 버팀.", "Ordering and shipping systems down; plants disrupted, orders taken by hand.")),
 ("2025-09-26", ("한국", "Korea"), "no", "", ("국가정보자원관리원 대전 화재 — 정부 전산 대규모 중단", "Fire at Korea's national data centre — government systems down"), ("배터리 화재로 정부 온라인 서비스 수백 개가 멈춤. 사이버공격은 아니지만 백업·이중화의 중요성을 보여 줌.", "A battery fire took hundreds of government services offline — not an attack, but a lesson in backup and redundancy.")),
 ("2025-09-19", ("유럽 공항", "European airports"), "atk", "ransom", ("공항 체크인 시스템 랜섬웨어 — 히스로·브뤼셀·베를린", "Airport check-in ransomware — Heathrow, Brussels, Berlin"), ("콜린스 에어로스페이스의 공용 체크인 소프트웨어가 공격받아 여러 공항이 수기 체크인.", "Collins Aerospace's shared check-in software was hit; airports reverted to manual check-in.")),
 ("2025-09", ("영국", "UK"), "atk", "ot", ("재규어랜드로버 — 공장 약 5주 생산 중단", "Jaguar Land Rover — plants halted ~5 weeks"), ("영국 역사상 경제 피해가 가장 큰 사이버 사건 중 하나로 평가, 협력업체 연쇄 피해.", "Rated among the costliest cyber incidents in UK history, with knock-on harm to suppliers.")),
 ("2025-09", ("한국", "Korea"), "atk", "api", ("KT 불법 기지국 무단 소액결제 · 롯데카드 대규모 유출", "KT rogue base-station payments · Lotte Card breach"), ("불법 초소형 기지국으로 이용자 몰래 소액결제, 롯데카드 고객 약 297만 명 정보 유출.", "Rogue femtocells used for unauthorised micro-payments; ~2.97m Lotte Card customers' data leaked.")),
 ("2025-06-09", ("한국", "Korea"), "atk", "ransom", ("예스24 랜섬웨어 — 서비스 수일 중단 · SGI서울보증(7월)", "Yes24 ransomware — days offline · SGI Seoul Guarantee (July)"), ("온라인 서점·공연 예매가 며칠간 멈추고, 7월에는 보증보험 전산도 랜섬웨어로 마비.", "Bookstore and ticketing down for days; in July a guarantee insurer was also paralysed.")),
 ("2025-04-18", ("한국", "Korea"), "atk", "malware", ("SK텔레콤 유심 정보 유출", "SK Telecom USIM data breach"), ("핵심 서버에 악성코드, 가입자 유심 관련 정보 약 2,700만 건 유출. 유심 무상 교체 대란.", "Malware on core servers leaked ~27m USIM records, triggering mass SIM replacement.")),
 ("2025-04", ("영국", "UK"), "atk", "ransom", ("M&S 랜섬웨어 — 온라인 주문 장기 중단", "M&S ransomware — online orders halted for weeks"), ("사회공학으로 협력사를 거쳐 침투, 온라인 판매가 수주간 멈춤.", "Entered via a contractor using social engineering; online sales stopped for weeks.")),
 ("2025-02-21", ("세계", "Global"), "atk", "wallet", ("바이비트 약 15억 달러 탈취", "Bybit ~$1.5bn theft"), ("FBI가 북한 TraderTraitor 소행으로 발표. 2026년 바이낸스 이전까지 최대 기록.", "FBI attributed it to North Korea's TraderTraitor; the record until Binance in 2026.")),
 ("2024-07-19", ("세계", "Global"), "no", "", ("크라우드스트라이크 업데이트 오류 — 윈도 약 850만 대 멈춤", "CrowdStrike update error — ~8.5m Windows machines down"), ("공격이 아니라 보안 소프트웨어 업데이트 실수. 항공·병원·은행이 전 세계적으로 멈춤.", "Not an attack but a faulty security update; airlines, hospitals and banks stopped worldwide.")),
 ("2024-02-21", ("미국", "US"), "atk", "ransom", ("체인지 헬스케어 랜섬웨어 — 미국 의료 결제 마비", "Change Healthcare ransomware — US medical payments frozen"), ("약 1억 9천만 명 정보 유출, 병원·약국 청구가 수주간 마비.", "~190m people's data; hospital and pharmacy billing frozen for weeks.")),
 ("2022-02-24", ("유럽", "Europe"), "atk", "gnss", ("위성통신 KA-SAT 마비 (러시아 침공 당일)", "KA-SAT satellite network knocked out (day of the invasion)"), ("수만 대 단말 마비, 독일 풍력발전기 약 5,800기 원격감시 중단.", "Tens of thousands of terminals bricked; remote monitoring of ~5,800 German wind turbines lost.")),
 ("2021-05-07", ("미국", "US"), "atk", "ransom", ("콜로니얼 파이프라인 — 美 동부 연료 공급 중단", "Colonial Pipeline — US East Coast fuel halted"), ("송유관 6일 가동 중단, 주유소 사재기. 회사가 약 440만 달러 지불.", "Pipeline shut 6 days; panic buying at pumps; company paid ~$4.4m.")),
 ("2021-02-05", ("미국", "US"), "atk", "ics", ("올즈마 정수장 — 수산화나트륨 투입량 조작 시도", "Oldsmar water plant — attempt to raise lye dosing"), ("운영자가 화면 이상을 보고 즉시 되돌려 식수 피해 없음.", "An operator spotted it and reversed it; no harm to drinking water.")),
 ("2020-12-13", ("미국·세계", "US & global"), "atk", "supply", ("솔라윈즈 공급망 공격", "SolarWinds supply-chain attack"), ("업데이트에 심은 뒷문으로 미국 정부기관·기업 다수 침투.", "A back door in an update reached many US agencies and firms.")),
 ("2017-06-27", ("세계", "Global"), "atk", "wiper", ("낫페트야 — 머스크 등 세계 기업 마비", "NotPetya — Maersk and others crippled"), ("랜섬웨어로 위장한 파괴형 공격. 항만·물류·제약 등 피해 100억 달러 이상 추정.", "A wiper disguised as ransomware; estimated damage above $10bn.")),
 ("2017-05-12", ("세계", "Global"), "atk", "ransom", ("워너크라이 — 150여 개국 20만 대 이상", "WannaCry — 200,000+ machines in ~150 countries"), ("영국 NHS 병원 진료 차질. 미국 등은 북한 소행으로 발표.", "UK NHS care disrupted; the US and others attributed it to North Korea.")),
 ("2015-12-23", ("우크라이나", "Ukraine"), "atk", "ics", ("우크라이나 전력망 공격 — 약 23만 명 정전", "Ukrainian grid attack — ~230,000 lose power"), ("사이버공격으로 일어난 첫 대규모 정전으로 기록.", "Recorded as the first large blackout caused by a cyberattack.")),
 ("2014-12-15", ("한국", "Korea"), "atk", "malware", ("한국수력원자력 자료 유출·협박", "KHNP data leak and threats"), ("원전 도면 등 공개하며 가동 중단 협박. 정부는 북한 소행으로 발표.", "Plant documents leaked with threats to halt reactors; government blamed North Korea.")),
 ("2013-03-20", ("한국", "Korea"), "atk", "wiper", ("3·20 사이버테러 — 방송·금융 전산망 마비", "20 March 2013 — broadcasters and banks paralysed"), ("방송사·은행 PC 약 4만 8천 대 하드디스크 파괴. 정부는 북한 소행으로 발표.", "~48,000 PCs at broadcasters and banks wiped; government blamed North Korea.")),
 ("2009-07-07", ("한국·미국", "Korea & US"), "atk", "ddos", ("7·7 디도스 — 청와대·국회·은행 사이트 마비", "7 July 2009 DDoS — presidential office, parliament and banks offline"), ("좀비 PC로 한미 주요 사이트를 사흘간 공격.", "Botnets hit major Korean and US sites for three days.")),
]

STATS = [("1,236", ("2026년 상반기 국내 침해사고", "Korean incidents, H1 2026"), ("전년 대비 19%↑", "up 19% y/y")),
         ("145", ("랜섬웨어 신고", "Ransomware reports"), ("76.8%↑", "up 76.8%")),
         ("373", ("디도스 공격", "DDoS attacks"), ("56.7%↑", "up 56.7%")),
         ("63억 달러", ("바이낸스 탈취액 (2026.10)", "Binance theft (Oct 2026)"), ("역대 최대", "largest ever"))]

CHAIN = [(("1. 출발점", "1. Trigger"), ("사이버공격 또는 큰 시스템 장애", "A cyberattack or a major system failure"), ("서버·통신망·금융망·산업제어 시스템", "Servers, networks, finance, industrial control")),
         (("2. 전력", "2. Power"), ("정전·전력 불안정", "Outages and instability"), ("조명·냉난방·충전·물류 설비", "Light, heating, charging, logistics")),
         (("2. 통신·금융", "2. Comms & money"), ("데이터·결제 서비스 차질", "Data and payments disrupted"), ("휴대전화·인터넷·카드·ATM", "Phones, internet, cards, ATMs")),
         (("3. 물·식량", "3. Water & food"), ("정수장·냉장·물류 차질", "Water plants, cold chain, logistics"), ("식수 위생, 신선식품 공급", "Drinking water, fresh food")),
         (("3. 교통·의료", "3. Transport & health"), ("운항·병원·의약품 지연", "Flights, hospitals, medicines"), ("항공·선박·응급의료", "Air, shipping, emergency care")),
         (("4. 사회·경제", "4. Society"), ("경제활동 감소, 취약계층 부담", "Economic slowdown, strain on the vulnerable"), ("생필품 부족, 소득 손실", "Shortages, lost income"))]

PREP = [(("전력", "Power"), ("보조배터리·손전등·비상조명", "Power banks, torches, emergency lights"), ("UPS·비상발전·필수설비 전력 우선순위", "UPS, generators, power priority for critical kit"), ("전력망 복원·비상발전·취약계층 공급", "Grid restoration, backup power for the vulnerable")),
        (("통신", "Comms"), ("종이 연락망·휴대용 라디오", "Paper contact list, portable radio"), ("대체 연락수단·비상공지·전화·SMS", "Fallback contact, emergency notices, phone/SMS"), ("재난방송·이중화 통신·복구체계", "Emergency broadcasts, redundant networks")),
        (("금융", "Money"), ("소액 현금·결제수단 분산", "Some cash, more than one way to pay"), ("거래 승인 이중화·보안접근 통제", "Dual approval, access control"), ("지급결제 안정성·예금자 보호", "Payment stability, deposit protection")),
        (("식수", "Water"), ("가족별 비상 식수(1인 하루 약 4L)", "Emergency water (~4 L per person per day)"), ("급수·위생 계획", "Water and sanitation plan"), ("정수시설 수동운전·수질 감시", "Manual operation and water-quality monitoring")),
        (("식량", "Food"), ("상온 비축식품·유통기한 관리", "Shelf-stable food, rotation"), ("냉장 온도 경보·수동 점검·안전 폐기", "Cold-chain alarms, manual checks, safe disposal"), ("식품 공급망·냉동물류 연속성", "Food supply and cold-chain continuity")),
        (("의료", "Health"), ("처방약·응급용품·의료정보", "Prescriptions, first aid, medical info"), ("의료기기 보호·의약품 냉각 관리", "Protect medical devices and cold storage"), ("응급의료·의약품 공급·환자 이송", "Emergency care, medicine supply, transfers")),
        (("정보보안", "Security"), ("다중인증·업데이트·백업", "Multi-factor login, updates, backups"), ("오프라인 백업·권한 최소화·복구 훈련", "Offline backups, least privilege, recovery drills"), ("핵심시설 보안점검·침해대응 협력", "Critical-site checks, incident cooperation")),
        (("교통", "Transport"), ("도보·대중교통 대체 경로", "Alternative routes on foot or transit"), ("수동 운영·안전 중단 절차", "Manual operation, safe-stop procedures"), ("항공·철도·항만 복구계획", "Air, rail and port recovery plans"))]

TODO = {
 "p": [("손전등·보조배터리를 준비하고 평소 충전 상태를 확인", "Keep torches and power banks charged"),
       ("가족 연락처와 집결장소를 종이에 적어 보관, 라디오로 공식 안내 받기", "Write family contacts and meeting points on paper; keep a radio for official alerts"),
       ("물·즉석식품·처방약·위생용품 3일분부터", "Water, ready-to-eat food, prescriptions and hygiene items for 3 days to start"),
       ("휴대전화·컴퓨터·은행·메일 계정에 다중인증, 중요 파일 별도 백업", "Multi-factor login on phone, computer, bank and email; back up key files"),
       ("정전·결제 장애용 소액 현금. 사재기·불필요한 대출은 하지 않기", "A little cash for outages; no panic buying or unnecessary loans"),
       ("모르는 문자·메일 링크와 '긴급' 송금 요청은 바로 누르지 않기", "Don't tap unknown links or rush 'urgent' payment requests")],
 "b": [("중요 서비스 목록과 복구 우선순위(RTO·RPO)를 문서로", "List critical services and recovery targets (RTO/RPO)"),
       ("오프라인·분리 백업을 두고 실제로 복구되는지 시험", "Keep offline backups and test that they restore"),
       ("원격접속 되는 설비·냉장장치·제어기기 전수 점검, 인터넷 노출 차단", "Audit every remotely reachable device, fridge controller and PLC; take them off the open internet"),
       ("계정 권한 최소화, 다중인증, 외주·협력업체 접속 점검", "Least privilege, multi-factor login, review contractor access"),
       ("클라우드·금융·물류 장애를 가정한 대체 업무절차와 훈련", "Fallback procedures and drills for cloud, payment and logistics outages"),
       ("외부 접점(조회 API·관리도구·방치 파일) 점검과 보안패치", "Patch and review side doors: lookup APIs, admin tools, forgotten files")],
 "g": [("전력·식수·교통·응급의료·재난통신의 상호 의존도 파악", "Map dependencies between power, water, transport, emergency care and alerts"),
       ("운영기술(OT)망과 업무망의 연결지점·원격접속 통제, 이상징후 감시", "Control links and remote access between OT and IT networks; watch for anomalies"),
       ("정수장·냉장시설·병원의 수동 운영과 비상 공급 가능 여부 점검", "Check manual operation and emergency supply at water plants, cold stores and hospitals"),
       ("기관 간 사고 통보·대국민 소통 절차와 복구훈련 정례화", "Regular incident-reporting, public-communication and recovery drills")]}

CALL = [("118", ("KISA 인터넷침해대응센터 (해킹·개인정보 침해)", "KISA cyber incident centre (hacking, data breaches)")),
        ("182", ("경찰청 사이버범죄 신고·상담", "Police cybercrime reports")),
        ("1332", ("금융감독원 (금융 피해·보이스피싱)", "Financial Supervisory Service (financial fraud)"))]

RUMOR = [(("'11월 17일 전 세계 정전'설", "'Global blackout on 17 November'"),
          ("2026년 11월 17일 미국 동부시간 오후 2시 20분에 FEMA·FCC 전국 비상경보 시험이 있습니다(FCC 9월 16일 공지). TV·라디오에 약 1분간 시험 메시지를 내보내는 것이며 전력 차단과 무관합니다. 전 세계 정전을 예고하는 공식 정보는 없습니다.",
           "On 17 Nov 2026 at 2:20 pm US Eastern, FEMA and the FCC run a nationwide Emergency Alert System test (announced 16 Sep): about one minute of test messages on TV and radio. It has nothing to do with cutting power, and no official source predicts a global blackout.")),
         (("'여러 나라 장애가 하나의 사이버전쟁'설", "'All these outages are one cyberwar'"),
          ("같은 시기에 장애가 몰렸다고 같은 공격자의 소행은 아닙니다. 미국 항공(통신 장애), 일본 신용금고(장비 고장), 파라과이 은행(지급능력 위기)은 원인이 서로 다릅니다. 실제 공격은 사건별 조사로 따로 확인해야 합니다.",
           "Outages clustering in time does not mean one attacker. US flights (telecom fault), Japan's shinkin banks (hardware) and Paraguay's bank (insolvency) have different causes; attacks must be confirmed case by case.")),
         (("'AI가 전력·금융을 정해진 날 마비시킨다'는 경고", "'AI will shut down power and finance on a set date'"),
          ("빌 게이츠(2026.10)와 세계경제포럼은 AI 악용 사이버공격이 늘 수 있다는 일반적 위험을 경고했을 뿐, 특정 날짜의 동시 마비를 예고한 것은 아닙니다.",
           "Bill Gates (Oct 2026) and the World Economic Forum warned that AI-assisted attacks may grow — a general risk, not a forecast of a shutdown on a given date."))]

SRC = [
 ("국민일보 — 북 해킹조직 국내 서버 30곳 공격 (2026.11.15)", "https://www.kmib.co.kr/article/20261115501263"),
 ("국민일보 — 같은 기사(메타엠·코인원)", "https://www.kmib.co.kr/article/20261115501263"),
 ("서울신문 — 거래소 5곳 해킹 수난사 (2026.11.15)", "https://seoul.co.kr/news/economy/2026/11/15/20261115500055"),
 ("안랩 ASEC — 2026년 10월 국내외 주요 침해사고", "https://asec.ahnlab.com/ko/96187/"),
 ("Secucenter — Black October 2026 사고 목록", "https://www.secucenter.com/blog/black-october-2026-biggest-cyberattacks-list/"),
 ("Al Jazeera — FBI, 바이낸스 63억 달러 북한 지목 (2026.11.1)", "https://aljazeera.com/news/2026/11/1/fbi-blames-north-korea-for-record-6-3bn-crypto-heist"),
 ("BleepingComputer — FBI links $6.3bn Binance heist to North Korea", "https://www.bleepingcomputer.com/news/security/fbi-links-63-billion-binance-crypto-heist-to-north-korean-hackers/"),
 ("BleepingComputer — 유럽 슈퍼마켓 냉장설비 공격", "https://bleepingcomputer.com/news/security/hackers-disrupt-refrigeration-systems-at-european-supermarkets"),
 ("Help Net Security — 프랑스·벨기에·네덜란드 식품점 공격 (2026.10.12)", "https://helpnetsecurity.com/2026/10/12/france-cyberattack-supermarket-freezers"),
 ("BleepingComputer — 프랑스 혈액기관 냉각설비 공격", "https://bleepingcomputer.com/news/security/cyberattack-disrupts-blood-storage-refrigeration-systems-in-france"),
 ("Check Point Research — 2026년 11월 9일 위협 보고", "https://research.checkpoint.com/2026/9th-november-threat-intelligence-report/"),
 ("Secucenter — 일본 Mr. Max 등 10월 사고", "https://www.secucenter.com/blog/black-october-2026-biggest-cyberattacks-list/"),
 ("Secucenter — 10월 공급망 공격·PHP 취약점", "https://www.secucenter.com/blog/black-october-2026-biggest-cyberattacks-list/"),
 ("The Next Web — Vivit Africa LNG, 한 달 새 세 번째 선박 사이버 의심 사례 (2026.9.18)", "https://thenextweb.com/news/vivit-africa-lng-suspected-cyberattack-italy"),
 ("MPR News — FAA 전국 지상 대기 (2026.11.13)", "https://www.mprnews.org/story/2026/11/13/national-ground-stop-issued-by-faa-for-us-airports"),
 ("FAA — 전국 지상 대기 성명", "https://www.faa.gov/newsroom/faa-statement-nationwide-ground-stop"),
 ("WSVN — Microsoft 365 대규모 장애 복구", "https://wsvn.com/news/us-world/microsoft-365-services-are-coming-back-after-major-outage/"),
 ("SBS Biz — 법무부 출국승객 심사시스템 장애", "https://biz.sbs.co.kr/amp/article/20000343940"),
 ("Korea Times — 인천공항 네트워크 장애와 위기 대응", "https://www.koreatimes.co.kr/business/companies/20261102/incheon-airports-network-fiasco-raises-questions-over-crisis-readiness"),
 ("Nippon.com — 서일본 신용금고 128곳 장애 (2026.11.6)", "https://www.nippon.com/en/articles/-/57039"),
 ("Al Jazeera — 파라과이 Ueno 은행 붕괴 (2026.11.6)", "https://www.aljazeera.com/amp/news/2026/11/6/how-paraguays-ueno-collapse-is-only-its-latest-banking-crisis"),
 ("Al Jazeera — 플로리다 Learjet 추락 9명 사망 (2026.11.2)", "https://aljazeera.com/news/2026/11/2/nine-die-in-cataclysmic-florida-business-jet"),
 ("ABC News — 뉴올리언스 유람선 전원 구조 (2026.11.13)", "https://abcnews.com/US/vessel-collision-port-new-orleans-emergency-crews-responding/story?id=138119847"),
 ("MTN — 2026 상반기 침해사고 1,236건 (과기정통부·KISA)", "https://news.mtn.co.kr/news-detail/2026073017241228361"),
 ("FCC — 2026년 11월 17일 전국 비상경보 시험 공지 (DA 26-989)", "https://docs.fcc.gov/public/attachments/DA-26-989A1.txt"),
 ("CISA — 올즈마 정수장 침해 권고 (AA21-042A)", "https://www.cisa.gov/news-events/alerts/2021/02/11/compromise-us-water-treatment-facility"),
 ("보안뉴스 — 한전ON·조달망 뚫려 개인정보 152만여건 유출 (2026-11-22)", "https://www.boannews.com/news/articleView.html?idxno=147429"),
 ("파이낸셜뉴스 — 한전서 개인정보 약 152만건 유출 (2026-11-22)", "https://www.fnnews.com/news/202611221824548243"),
 ("전자신문 — 인터넷우체국 해킹, 하루치만 11만명 (2026-11-28)", "https://www.etnews.com/20261128000047"),
 ("아시아투데이 — 우본 \"11.3만명 개인정보 유출 확인\" (2026-11-28)", "https://www.asiatoday.co.kr/kn/view.php?key=20261128010010923"),
 ("전자신문 — 다나와 해킹으로 개인정보 유출, 사흘째 서비스 중단 (2026-11-28)", "https://www.etnews.com/20261128000028"),
 ("Brussels Signal — Commission confirms AI-driven cyberattack (2026-11-19)", "https://brusselssignal.eu/2026/11/european-commission-confirms-ai-driven-cyberattack-weeks-after-detecting-it/"),
 ("Business Today — European Commission faces cyberattack (2026-11-19)", "https://www.businesstoday.in/technology/news/story/european-commission-faces-cyberattack-investigation-underway-into-possible-data-leak-568546-2026-11-19"),
]

# Free-licence related photos (Unsplash License) — not photos of the incidents themselves.
PH = {"srv": ("photo-1762163516269-3c143e04175c", "server-rack-with-blinking-green-lights-VHmBX7FnXw0"),
      "rack": ("photo-1584169417032-d34e8d805e8b", "server-room-aisle-with-metal-equipment-racks-lVZjvw-u9V8"),
      "lap": ("photo-1542762933-ab3502717ce7", "turned-on-black-laptop-1TFbqhRlCCc"),
      "btc": ("photo-1644924735973-0ba06d83268e", "a-golden-bit-coin-sitting-on-top-of-a-table-z0gszFk1tYk"),
      "atm": ("photo-1539622287262-61e066a2c534", "grayscale-photo-of-atm-machine-9f7s4aLatpw"),
      "shop": ("photo-1604719312566-8912e9227c6a", "grocery-store-aisle-with-stocked-shelves-ivfp_yxZuYQ"),
      "blood": ("photo-1683791895200-201c0c40310f", "blood-bag-in-clinical-setting-0ZZo5o00o80"),
      "ship": ("photo-1560134025-a119c071bf16", "a-large-cargo-ship-in-the-middle-of-the-ocean-EHt9VrQnUc8"),
      "tower": ("photo-1782999236858-32f90b3f121e", "modern-airport-control-tower-with-a-radar-dome-WGyw9o5wZDA"),
      "board": ("photo-1490430657723-4d607c1503fc", "a-low-angle-shot-of-a-departure-board-at-an-airport-9qQTUYm4ss4")}
REC_PH = ["srv", "srv", "tower", "srv", "srv", "lap", "rack", "btc", "atm", "lap", "lap", "btc", "shop", "blood", "rack", "srv", "lap", "lap", "rack", "lap", "srv", "ship", "tower", "lap", "board", "atm", "atm", "tower", "ship"]
assert len(REC_PH) == len(REC)

# Where to report, by country (checked 2026-11-15 against official sites where marked ✓). (iso, name(ko,en), [(contact, desc(ko,en))])
CALLW = [
 ("KR", ("대한민국", "South Korea"), [("118", ("KISA 인터넷침해대응센터 — 해킹·개인정보 침해 ✓", "KISA cyber incident centre — hacking, data breaches ✓")), ("182", ("경찰청 사이버범죄 신고·상담 (ecrm.police.go.kr)", "Police cybercrime reports (ecrm.police.go.kr)")), ("1332", ("금융감독원 — 금융 피해·보이스피싱", "Financial Supervisory Service — financial fraud")), ("+82-2-3210-0404", ("해외에서 피해 시 외교부 영사콜센터", "Consular call centre if you are hit abroad"))]),
 ("US", ("미국", "United States"), [("1-844-SAY-CISA", ("CISA 사이버 사고 신고 (1-844-729-2472, cisa.gov/report) ✓", "CISA incident reporting (1-844-729-2472, cisa.gov/report) ✓")), ("ic3.gov", ("FBI 인터넷범죄신고센터 — 개인·기업 피해", "FBI Internet Crime Complaint Center"))]),
 ("JP", ("일본", "Japan"), [("110", ("긴급 시 경찰. 비긴급은 도도부현 경찰 사이버범죄 상담창구 ✓", "Police in an emergency; otherwise prefectural police cybercrime desks ✓")), ("03-5978-7509", ("IPA 정보보안 안심상담창구 ✓", "IPA security help desk ✓")), ("188", ("소비자 핫라인 — 사기·소비자 피해 ✓", "Consumer hotline — scams ✓"))]),
 ("GB", ("영국", "United Kingdom"), [("0300 123 2040", ("Report Fraud (구 Action Fraud, 2025.12 변경) — 사이버범죄·사기, reportfraud.police.uk ✓", "Report Fraud (formerly Action Fraud, from Dec 2025) — cybercrime and fraud, reportfraud.police.uk ✓")), ("report.ncsc.gov.uk", ("NCSC — 기관 사이버 사고 신고", "NCSC — organisational incident reporting"))]),
 ("FR", ("프랑스", "France"), [("17cyber.gouv.fr", ("17Cyber — 경찰·헌병대 통합 사이버 피해 신고·지원 ✓", "17Cyber — police and gendarmerie one-stop cyber help ✓")), ("cybermalveillance.gouv.fr", ("개인·기업 피해 지원", "Help for individuals and firms"))]),
 ("DE", ("독일", "Germany"), [("0800 274 1000", ("BSI 서비스센터 (평일, 무료) ✓", "BSI service centre (weekdays, free) ✓")), ("110", ("긴급 시 경찰. 각 주 경찰 온라인 신고 가능", "Police emergency; state police online reporting"))]),
 ("ES", ("스페인", "Spain"), [("017", ("INCIBE 사이버보안 무료 상담 ✓", "INCIBE free cybersecurity helpline ✓"))]),
 ("NL", ("네덜란드", "Netherlands"), [("0900-8844", ("경찰 비긴급 번호 — 사이버범죄 신고", "Police non-emergency — cybercrime reports")), ("ncsc.nl", ("국가사이버보안센터 — 기관 신고", "National Cyber Security Centre — organisations"))]),
 ("BE", ("벨기에", "Belgium"), [("ccb.belgium.be", ("사이버보안센터(CCB) 사고 신고", "Centre for Cybersecurity Belgium incident reporting")), ("safeonweb.be", ("피싱 메일 신고: suspicious@safeonweb.be", "Forward phishing to suspicious@safeonweb.be"))]),
 ("IE", ("아일랜드", "Ireland"), [("ncsc.gov.ie", ("국가사이버보안센터 — 기관 사고 신고", "National Cyber Security Centre — incident reporting")), ("112 / 999", ("긴급 시 경찰(Garda)", "Garda in an emergency"))]),
 ("SE", ("스웨덴", "Sweden"), [("114 14", ("경찰 비긴급 번호", "Police non-emergency")), ("cert.se", ("CERT-SE — 사고 신고", "CERT-SE — incident reporting"))]),
 ("IT", ("이탈리아", "Italy"), [("commissariatodips.it", ("우정·사이버 경찰 온라인 신고", "Postal and cyber police online reports")), ("csirt.gov.it", ("CSIRT Italia — 기관 사고 신고", "CSIRT Italia — organisations"))]),
 ("UA", ("우크라이나", "Ukraine"), [("cert.gov.ua", ("CERT-UA — 사이버 사고 신고", "CERT-UA — incident reporting")), ("102", ("경찰", "Police"))]),
 ("IN", ("인도", "India"), [("1930", ("국가 사이버범죄 신고 헬프라인, cybercrime.gov.in ✓", "National cybercrime helpline, cybercrime.gov.in ✓")), ("CERT-In", ("기관 사고 신고: incident@cert-in.org.in", "Organisations: incident@cert-in.org.in"))]),
 ("AU", ("호주", "Australia"), [("1300 CYBER1", ("호주 사이버보안 핫라인 (1300 292 371), cyber.gov.au ReportCyber ✓", "Australian Cyber Security Hotline (1300 292 371), ReportCyber at cyber.gov.au ✓"))]),
 ("CA", ("캐나다", "Canada"), [("1-833-CYBER-88", ("캐나다 사이버보안센터 (1-833-292-3788), cyber.gc.ca ✓", "Canadian Centre for Cyber Security (1-833-292-3788), cyber.gc.ca ✓")), ("1-888-495-8501", ("캐나다 사기방지센터", "Canadian Anti-Fraud Centre"))]),
 ("SG", ("싱가포르", "Singapore"), [("go.gov.sg/csa-cyber-aid", ("SingCERT 사이버 지원 도구 ✓", "SingCERT Cyber Aid ✓")), ("police.gov.sg", ("경찰 온라인 신고(e-services) ✓", "Police e-services report ✓"))]),
 ("CN", ("중국", "China"), [("110", ("경찰", "Police")), ("96110", ("반사기(사기 예방) 경고 전화", "Anti-fraud warning line"))]),
]

# Map points (lon, lat, place ko, place en) per REC entry, same order as REC. [] = global, no single location.
SEO = (126.98, 37.57, "서울", "Seoul")
REC_PTS = [
 [(127.29, 36.48, "세종(우정사업본부)", "Sejong (Korea Post HQ)")],
 [(127.03, 37.49, "서울(다나와)", "Seoul (Danawa)")],
 [(4.35, 50.85, "브뤼셀(EU 집행위)", "Brussels (European Commission)")],
 [(126.71, 35.02, "나주(한전 본사)", "Naju (KEPCO HQ)")],
 [SEO, (-77.04, 38.90, "미국", "US"), (139.69, 35.69, "도쿄", "Tokyo"), (77.21, 28.61, "뉴델리", "New Delhi")],
 [SEO], [SEO, (128.88, 35.23, "김해(인제대)", "Gimhae"), (127.38, 36.35, "대전(조폐공사)", "Daejeon")], [SEO], [SEO], [SEO], [SEO],
 [(125.75, 39.03, "평양 (FBI 지목)", "Pyongyang (FBI attribution)")],
 [(2.35, 48.86, "프랑스", "France"), (4.35, 50.85, "벨기에", "Belgium"), (4.90, 52.37, "네덜란드", "Netherlands"), (-6.26, 53.35, "아일랜드", "Ireland"), (6.13, 49.61, "룩셈부르크", "Luxembourg"), (18.07, 59.33, "스웨덴", "Sweden")],
 [(2.36, 48.92, "파리권(EFS)", "Paris area (EFS)")],
 [(30.32, 59.94, "상트페테르부르크", "St Petersburg")],
 [],
 [(30.52, 50.45, "키이우", "Kyiv"), (37.62, 55.75, "모스크바", "Moscow")],
 [(-73.79, 40.73, "뉴욕 퀸즈", "Queens, NY")],
 [(139.69, 35.69, "도쿄", "Tokyo")],
 [], [],
 [(12.60, 45.10, "이탈리아 앞바다", "Off Italy"), (-93.30, 29.80, "루이지애나", "Louisiana")],
 [(-77.04, 38.90, "미국 전역(FAA)", "US (FAA)")],
 [(-122.12, 47.67, "레드먼드", "Redmond"), (-0.13, 51.50, "런던", "London")],
 [(126.44, 37.46, "인천공항", "Incheon Airport")],
 [(135.50, 34.69, "서일본", "Western Japan")],
 [(-57.58, -25.26, "아순시온", "Asunción")],
 [(-80.20, 26.60, "팜비치카운티", "Palm Beach County")],
 [(-90.07, 29.95, "뉴올리언스", "New Orleans")],
]
assert len(REC_PTS) == len(REC)
HIST_PTS = [[(139.69, 35.69, "도쿄", "Tokyo")], [(127.38, 36.35, "대전", "Daejeon")], [(-0.45, 51.47, "히스로", "Heathrow"), (4.48, 50.90, "브뤼셀", "Brussels"), (13.50, 52.36, "베를린", "Berlin")],
 [(-1.51, 52.41, "코번트리", "Coventry")], [SEO], [SEO], [SEO], [(-0.13, 51.50, "런던", "London")], [(55.27, 25.20, "두바이", "Dubai")], [(-97.74, 30.27, "오스틴", "Austin")],
 [(-86.78, 36.16, "내슈빌", "Nashville")], [(10.0, 51.0, "독일", "Germany")], [(-84.39, 33.75, "애틀랜타", "Atlanta")], [(-82.66, 28.03, "올즈마", "Oldsmar")], [(-97.74, 30.27, "오스틴", "Austin")],
 [(30.52, 50.45, "키이우", "Kyiv")], [(-0.13, 51.50, "런던(NHS)", "London (NHS)")], [(24.71, 48.92, "이바노프란키우스크", "Ivano-Frankivsk")], [(129.21, 35.86, "경주", "Gyeongju")], [SEO], [SEO]]
assert len(HIST_PTS) == len(HIST)

# ── 원격 공격에 노출된 것들 (exposed targets). Each: key, colour, title, how it is reached, real case, what to do, sources.
EXPOSE = [
 ("plane", "#5fd8ff", ("항공기", "Aircraft"),
  ("위성항법(GPS) 신호를 교란·위조하면 조종석 화면의 위치·시각이 틀어집니다. 기내 와이파이·정비 데이터 링크도 연결 지점입니다.", "Jamming or faking satellite navigation (GPS) signals puts the wrong position and time on cockpit displays. In-flight Wi-Fi and maintenance data links are other entry points."),
  ("2023년 이후 발트해·중동 등 분쟁 지역 주변에서 GPS 교란·위조 신호를 겪는 여객기가 크게 늘었습니다. 조종사들은 관성항법과 지상 무선 항법으로 교차 확인하며 운항합니다.", "Since 2023, far more airliners have met GPS jamming and spoofing around conflict zones such as the Baltic and the Middle East. Pilots cross-check with inertial and ground-based radio navigation."),
  ("항공사·공항: 위조 신호 탐지 절차와 대체 항법 훈련. 승객: 공식 안내를 따르면 됩니다.", "Airlines and airports: spoofing detection and backup-navigation drills. Passengers: follow official notices."),
  [("GPS World — GNSS spoofing threatens airline safety", "https://www.gpsworld.com/gnss-spoofing-threatens-airline-safety-alarming-pilots-and-aviation-officials/")]),
 ("ship", "#59d6a4", ("선박", "Ships"),
  ("위성통신으로 연결된 항해·화물 감시 시스템과 선박자동식별장치(AIS)가 공격 지점입니다. AIS 위치를 위조하면 배가 엉뚱한 곳에 있는 것처럼 보입니다.", "Navigation and cargo-monitoring systems linked by satellite, and the ship's AIS position beacon, are the targets. A faked AIS position makes a ship appear somewhere it is not."),
  ("2026년 9월 한국 선사의 LNG 운반선이 일부 제어·화물 감시 시스템 접근을 잃고 이탈리아 앞바다에서 하역을 포기했습니다(조사 중). 2017년 NotPetya는 머스크의 항만·선적 시스템을 멈췄습니다.", "In September 2026 a Korean-owned LNG carrier lost access to some control and cargo-monitoring systems and gave up unloading off Italy (under investigation). In 2017 NotPetya halted Maersk's port and shipping systems."),
  ("선사: 선내 운항망과 사무망 분리, 위성통신 접속 계정 관리, 수동 항해 훈련.", "Shipping lines: separate ship operations networks from office IT, control satellite-link accounts, train for manual navigation."),
  [("The Next Web — Vivit Africa LNG", "https://thenextweb.com/news/vivit-africa-lng-suspected-cyberattack-italy")]),
 ("car", "#f2b24a", ("자동차·전기차", "Cars and EVs"),
  ("인터넷에 연결된 차는 휴대폰 앱과 제조사 서버를 거쳐 문 열기·시동·위치 조회를 원격으로 합니다. 서버나 앱에 구멍이 있으면 남이 같은 명령을 보낼 수 있습니다.", "Connected cars unlock, start and report their location through a phone app and the maker's servers. A flaw in either lets someone else send the same commands."),
  ("2015년 연구자들이 휴대전화망을 통해 달리는 지프 체로키의 브레이크·변속을 원격 조작해 140만 대가 리콜됐습니다. 2024년에는 번호판만으로 기아 차량의 위치 조회·문 열기·시동이 가능한 웹 취약점이 발견돼 수정됐습니다.", "In 2015 researchers remotely controlled a moving Jeep Cherokee's brakes and transmission over the mobile network, leading to a recall of 1.4 million vehicles. In 2024 a web flaw that let anyone locate, unlock and start Kia cars from the licence plate alone was found and fixed."),
  ("차주: 차량 소프트웨어 업데이트, 차량 앱 계정에 2단계 인증, 중고차는 이전 차주 연결 해제.", "Owners: update vehicle software, turn on two-step login for the car app, remove the previous owner's access on used cars."),
  [("Wired — Hackers remotely kill a Jeep on the highway (2015)", "https://www.wired.com/2015/07/hackers-remotely-kill-jeep-highway/"), ("Sam Curry — Hacking Kia (2024)", "https://samcurry.net/hacking-kia")]),
 ("grid", "#ff5d6c", ("전력망", "Power grid"),
  ("변전소를 원격으로 여닫는 제어 시스템(SCADA)에 침입하면 차단기를 내려 지역 전체를 정전시킬 수 있습니다.", "Breaking into the control systems (SCADA) that switch substations remotely lets an attacker open breakers and black out whole areas."),
  ("2015년 12월 우크라이나에서 공격자가 변전소 차단기를 원격으로 내려 약 23만 명이 정전을 겪었습니다. 사이버 공격으로 인한 첫 대규모 정전으로 기록됐습니다.", "In December 2015 attackers remotely opened substation breakers in Ukraine, cutting power to about 230,000 people — recorded as the first large blackout caused by a cyberattack."),
  ("가정: 손전등·보조배터리. 전력회사: 제어망 분리, 수동 복구 훈련.", "Households: torches and power banks. Utilities: isolated control networks, manual-restoration drills."),
  [("CISA — Cyber-attack against Ukrainian critical infrastructure", "https://cisa.gov/news-events/ics-alerts/ir-alert-h-16-056-01")]),
 ("solar", "#f2b24a", ("태양광 인버터", "Solar inverters"),
  ("지붕과 발전소의 인버터는 제조사 클라우드와 연결돼 원격으로 설정·차단됩니다. 수많은 인버터가 한꺼번에 꺼지면 전력망이 흔들릴 수 있습니다.", "Rooftop and plant inverters connect to the maker's cloud and can be configured or switched off remotely. Many switching off at once could destabilise the grid."),
  ("2025년 5월 로이터는 미국 전문가들이 중국산 인버터와 배터리에서 설명서에 없는 통신 장치를 발견했다고 보도했습니다.", "In May 2025 Reuters reported that US experts had found undocumented communication devices in Chinese-made inverters and batteries."),
  ("설치자·발전사업자: 인버터 원격 접속 목록 점검, 펌웨어 업데이트, 제조사 클라우드 연결 제한.", "Installers and plant owners: audit remote access to inverters, update firmware, limit vendor-cloud links."),
  [("pv magazine — Hidden devices found in Chinese-made inverters (Reuters)", "https://www.pv-magazine.com/2025/05/14/hidden-devices-found-in-chinese-made-inverters-in-the-us-reports-reuters/")]),
 ("water", "#5fd8ff", ("상수도", "Water plants"),
  ("정수장의 약품 투입·펌프를 조절하는 제어기가 인터넷에 노출되거나 기본 비밀번호를 쓰면 밖에서 조작할 수 있습니다.", "Controllers that set chemical dosing and pumps at water plants can be operated from outside if they are exposed online or keep default passwords."),
  ("2021년 미국 올즈마 정수장에서 원격 접속으로 가성소다 투입량을 100배 넘게 올리려는 시도가 있었고, 운영자가 바로 되돌렸습니다. 2023년 11월에는 미국 상수도 제어기(Unitronics)가 기본 비밀번호로 뚫린 사례가 잇따랐습니다.", "In 2021 someone used remote access to try to raise the lye dose at the Oldsmar, Florida water plant more than 100-fold; an operator reversed it at once. In November 2023 several US water utilities' Unitronics controllers were breached through default passwords."),
  ("가정: 비상용 식수. 운영기관: 제어기 기본 비밀번호 변경, 인터넷에서 분리, 수질 이상 경보.", "Households: emergency drinking water. Operators: change default passwords, take controllers off the internet, water-quality alarms."),
  [("CISA — Oldsmar water plant (AA21-042A)", "https://www.cisa.gov/news-events/cybersecurity-advisories/aa21-042a"), ("CISA — Exploitation of Unitronics PLCs in water systems (2023)", "https://www.cisa.gov/news-events/alerts/2023/11/28/exploitation-unitronics-plcs-used-water-and-wastewater-systems")]),
 ("med", "#ff5d6c", ("의료기기", "Medical devices"),
  ("심박조율기·인슐린 펌프처럼 무선으로 설정을 바꾸는 기기는 무선 명령이 위조될 위험이 있습니다. 병원의 영상장비·환자감시장치도 병원망에 연결돼 있습니다.", "Devices adjusted by radio, such as pacemakers and insulin pumps, risk forged wireless commands. Hospital imaging and patient monitors also sit on the hospital network."),
  ("2017년 미국 FDA는 무선 취약점 때문에 애벗(옛 세인트주드)의 심박조율기 약 46만5천 대에 펌웨어 업데이트를 권고했습니다. 실제 환자 피해 보고는 없었습니다.", "In 2017 the US FDA called for a firmware update to about 465,000 Abbott (formerly St. Jude) pacemakers because of a radio vulnerability. No patient harm was reported."),
  ("환자: 담당 의료진이 안내하는 기기 업데이트를 받기. 병원: 의료기기 목록 관리, 망 분리.", "Patients: take the device updates your care team offers. Hospitals: keep a device inventory and segment the network."),
  [("BioSpace — FDA recalls 465,000 St. Jude pacemakers over hacking fears", "https://www.biospace.com/fda-recalls-465-000-st-jude-medical-pacemakers-over-hacking-fears")]),
 ("train", "#59d6a4", ("철도", "Railways"),
  ("열차 무선망과 신호 시스템이 공격 지점입니다. 오래된 무선 방식은 암호화 없이 짧은 신호음만으로 비상정지가 걸리기도 합니다.", "Train radio and signalling are the targets. Some older radio systems trigger an emergency stop from a short, unencrypted tone sequence."),
  ("2023년 8월 폴란드에서 누군가 철도 무선 주파수로 '라디오-스톱' 신호를 보내 열차 약 20대가 멈췄습니다. 값싼 무선 장비만으로 가능했고 용의자 2명이 체포됐습니다.", "In August 2023 someone broadcast the 'Radio-Stop' signal on Polish railway frequencies and about 20 trains halted. It took only cheap radio gear; two suspects were arrested."),
  ("철도 운영사: 암호화된 디지털 무선(GSM-R 등) 전환, 이상 신호 감시.", "Rail operators: move to encrypted digital radio (such as GSM-R) and monitor for rogue signals."),
  [("The Record — Two arrested following Poland railway hack", "https://therecord.media/two-arrested-poland-railway-hack")]),
 ("sat", "#c3cedc", ("위성통신", "Satellite links"),
  ("위성 인터넷 단말(모뎀)은 관리 서버에서 원격으로 업데이트됩니다. 관리망이 뚫리면 수만 대의 단말을 한꺼번에 못 쓰게 만들 수 있습니다.", "Satellite internet terminals (modems) are updated remotely from a management server. If that network is breached, tens of thousands of terminals can be bricked at once."),
  ("2022년 2월 24일 러시아의 우크라이나 침공 당일, 비아샛 KA-SAT 위성망 단말 수만 대가 공격으로 먹통이 됐고, 독일 풍력발전기 약 5,800기의 원격 감시도 끊겼습니다.", "On 24 February 2022, the day Russia invaded Ukraine, tens of thousands of Viasat KA-SAT terminals were knocked out, and remote monitoring of about 5,800 German wind turbines was lost."),
  ("기관: 위성 단말 관리 계정 보호, 대체 통신 수단 확보.", "Organisations: protect terminal management accounts and keep a backup communication link."),
  [("Viasat — KA-SAT network cyber attack overview", "https://news.viasat.com/blog/corporate/ka-sat-network-cyber-attack-overview")]),
 ("crane", "#f2b24a", ("항만 크레인", "Port cranes"),
  ("컨테이너 크레인은 원격 진단·운전 소프트웨어로 제조사와 연결됩니다. 숨은 통신 장치가 있으면 밖에서 정보를 빼가거나 멈출 수 있다는 우려가 나옵니다.", "Container cranes link back to their maker for remote diagnostics and control software. Hidden communication devices raise fears of data leaks or remote shutdown."),
  ("2024년 미국 하원 조사에서 중국 ZPMC가 만든 일부 크레인에 항만이 요청하지 않은 휴대전화 통신 모뎀이 달려 있었던 것으로 나타났습니다. ZPMC는 보안 위협을 부인했습니다.", "A 2024 US House investigation found cellular modems that ports had not asked for on some cranes made by China's ZPMC. ZPMC denied posing a security threat."),
  ("항만: 장비 납품 시 통신 부품 검사, 원격 접속 차단 상태로 운영.", "Ports: inspect delivered equipment for communication parts and run with remote access closed."),
  [("SecurityWeek — House report shows Chinese cranes a security risk to US ports", "https://www.securityweek.com/house-report-shows-chinese-cranes-a-security-risk-to-us-ports/")]),
 ("iot", "#5fd8ff", ("CCTV·공유기 등 가정용 기기", "Cameras, routers and home devices"),
  ("기본 비밀번호를 그대로 쓰는 카메라·공유기는 자동으로 털려 '좀비 기기'가 됩니다. 이렇게 모인 수십만 대가 한꺼번에 공격에 쓰입니다.", "Cameras and routers left on default passwords are taken over automatically and become 'zombie' devices; hundreds of thousands of them then attack together."),
  ("2016년 미라이(Mirai) 악성코드가 기본 비밀번호의 카메라·공유기 수십만 대를 장악해 디도스 공격을 퍼부었고, 미국 DNS 업체 Dyn이 마비되며 트위터·넷플릭스 등 대형 사이트 접속이 끊겼습니다.", "In 2016 the Mirai malware seized hundreds of thousands of cameras and routers with default passwords and used them for DDoS, knocking out DNS provider Dyn and with it access to Twitter, Netflix and other big sites."),
  ("가정: 기본 비밀번호 바꾸기, 펌웨어 업데이트, 쓰지 않는 원격 접속 끄기.", "Households: change default passwords, update firmware, turn off remote access you do not use."),
  [("Cloudflare — What is the Mirai botnet?", "https://www.cloudflare.com/learning/ddos/glossary/mirai-botnet/")]),
 ("phone", "#ff5d6c", ("스마트폰", "Smartphones"),
  ("메시지 앱의 취약점을 이용하면 사용자가 아무것도 누르지 않아도(제로클릭) 휴대폰이 감염돼 카메라·마이크·메시지가 노출될 수 있습니다.", "Flaws in messaging apps can infect a phone without the user tapping anything (zero-click), exposing camera, microphone and messages."),
  ("2021년 국제앰네스티 등의 분석으로 스파이웨어 페가수스가 언론인·활동가의 아이폰에 제로클릭으로 설치된 사실이 확인됐고, 애플이 긴급 보안 업데이트를 냈습니다.", "In 2021 forensic work by Amnesty International and others confirmed the Pegasus spyware had been installed on journalists' and activists' iPhones with zero-click exploits; Apple issued emergency security updates."),
  ("개인: 운영체제·앱 바로 업데이트, 가끔 재부팅, 위험이 큰 사람은 잠금(Lockdown) 모드.", "Individuals: update the OS and apps promptly, restart now and then, and use Lockdown Mode if you are at high risk."),
  [("Amnesty — Forensic methodology report: how to catch Pegasus", "https://www.amnesty.org/en/latest/research/2021/07/forensic-methodology-report-how-to-catch-nso-groups-pegasus/")]),
]


# ---- 공용 실시간 추가분 (2026-12-01): data 브랜치 hz/cyber_add.json ----------------------------------------------
# 사이버 지도(/cyber/)와 실시간 상황판(/live/)이 같은 목록을 쓰도록, 검증된 새 사건을 이 파일 하나에만 넣으면
# 다음 자동 게시(13:37·18:37) 때 두 지도에 함께 반영된다. 형식이 틀리거나 출처가 없는 항목은 넣지 않는다(실패해도 게시 계속).
def _overlay():
    import json, os, re
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_branch", "hz", "cyber_add.json")
    try:
        j = json.load(open(p, encoding="utf-8"))
    except Exception:
        return 0
    global UPDATED
    have = {r[5][0] for r in REC}
    kinds = {t[0] for t in TYPES} | {""}
    hangul = re.compile(r"[ㄱ-힝]")
    added = 0
    for x in reversed(j.get("items") or []):
        try:
            d = str(x["date"]); assert re.fullmatch(r"20\d\d-\d\d-\d\d", d)
            v = x["v"]; assert v in ("atk", "susp", "no", "vuln")
            k = x.get("type", ""); assert k in kinds
            t = (x["title_ko"], x["title_en"]); ds = (x["desc_ko"], x["desc_en"]); nt = (x["note_ko"], x["note_en"])
            assert all(isinstance(s, str) and s.strip() for s in t + ds + nt)
            assert not any(hangul.search(s) for s in (t[1], ds[1], nt[1]))
            srcs = [(str(a), str(b)) for a, b in x["src"] if str(b).startswith("https://")]
            assert srcs and (v != "atk" or len(srcs) >= 1)
            pts = [(float(a), float(b), str(c), str(e)) for a, b, c, e in x["pts"]]
            assert pts and all(-180 <= a <= 180 and -90 <= b <= 90 for a, b, _, _ in pts)
            isos = [str(i)[:2].upper() for i in x.get("iso") or []]
            place = (str(x.get("place_ko") or ""), str(x.get("place_en") or ""))
        except Exception:
            continue
        if t[0] in have:
            continue
        idx = list(range(len(SRC), len(SRC) + len(srcs))); SRC.extend(srcs)
        REC.insert(0, (d, place, isos, v, k, t, ds, nt, idx)); REC_PTS.insert(0, pts); REC_PH.insert(0, "srv")
        have.add(t[0]); added += 1
    if added and str(j.get("updated", "")) > UPDATED:
        UPDATED = str(j["updated"])[:10]
    return added


OVERLAY_ADDED = _overlay()
