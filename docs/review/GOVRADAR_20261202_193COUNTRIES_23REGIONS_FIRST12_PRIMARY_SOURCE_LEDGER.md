# GOV RADAR — 193 countries + 23 special regions: actual stale queue and first 12 primary-source audit

**Created:** 2026-12-02 KST | **Mode:** REVIEW ONLY — NO PRODUCTION PUBLISH | **Cost:** no paid APIs or AI credits purchased.
**Authoritative baseline:** `live:public/data/todo.json` SHA `772a47cc17314f11b32d893343e90d0d9b71e5ce`, `generated=2026-12-01`. This file itself is stale; data/region pages can be newer. Snapshot is NOT a real-time service.

## Grounded denominators (recomputed for 2026-12-02 local calendar day)
- Countries: 193; **184** have `last_updated > 14 calendar days ago`, vs **174** stored in Dec-1 JSON (10 crossed the threshold overnight).
- Autonomous/special regions: 23; **22** exceed 14 days.
- Age is measured from metadata `updated`, not from per-notice source date. An old summary can still contain a valid fact, and a fresh timestamp alone proves nothing about source accuracy.
- **Mandatory gate:** do NOT update country `updated` unless official dated facts changed; require independent source original, actual procurement/award/financing status, Korean+English+five translated business-why mappings, Claude QA before publication.

## First 12 queue countries: evidence and explicit market-status labels
### BE — 벨기에 | SOURCE_SPOTCHECKED_AND_TRANSLATIONS_REVIEW_ONLY
Latest current public record: 2026-10-30
Facts: 2026-11-13 Belgian NIS2 2026-2029 budget and CISOaaS decisions; 2026-11-27 existing FOD Financien ICT contract ceiling increase.
Correct classification: policy + existing contract increase, not open tender
Sources:
- https://news.belgium.be/nl/verdeling-van-de-begroting-2026-2029-het-kader-van-de-europese-richtlijn-nis2
- https://news.belgium.be/nl/verduurzaming-van-de-coordinatie-en-ondersteuningscel-ciso-service
- https://news.belgium.be/nl/verhoging-van-het-plafond-van-een-overheidsopdracht-voor-informaticadiensten-voor-de-fod-financien

### BN — 브루나이 | SOURCE_LINK_FIXED_WAIT_CLAUDE_QA
Latest current public record: 2026-10-30
Facts: MOH DSS/AQ/PROC/B50K/2026-2027/054(QC): ISO 17025 calibration of 7 data loggers, BND5 document fee, closing 2027-01-09 14:00 local; official MOE tender list DP/JKSH/144.
Correct classification: 2026-11-30 MOH individual RFQ open through 2027-01-09; MOE schools two tenders close 2026-12-07
Sources:
- https://moh.gov.bn/tender/dss-aq-proc-b50k-2026-2027-054-qc/
- https://www.moe.gov.bn/tenders-and-quotations/
- https://moh.gov.bn/about-us/tenders-quotations/

### CO — 콜롬비아 | SOURCE_SPOTCHECKED_WAIT_CLAUDE_QA
Latest current public record: 2026-10-30
Facts: 2026-11-28 DNP COP700bn royalty reallocation, 409 municipalities across 16 departments; 2026-11-19 Airplan commitment US$1.5bn+ for six airports; current leader corroborated by president and Senate.
Correct classification: investment commitments / reconstruction funds, not direct open tender
Sources:
- https://www.presidencia.gov.co/prensa/Paginas/100-dias-del-Gobierno-Nacional-Con-cuantiosos-recursos-de-regalias-y-de-la-banca-multilateral-DNP-garantizo-20261128.aspx
- https://www.presidencia.gov.co/prensa/Paginas/Comunicado-Gobierno-Nacional-concreta-compromiso-de-inversion-superior-a-US-1-500-millones-para-modernizar-20261119.aspx
- https://www.senado.gov.co/index.php/el-senado/noticias/7506-como-fue-la-sesion-del-congreso-en-pleno-en-la-que-se-posesiono-abelardo-de-la-espriella

### CY — 키프로스 | PUBLISH_HOLD_CHRONOLOGY
Latest current public record: 2026-10-30
Facts: Official construction page published 2026-11-30 but says contract 'will be signed on 2026-11-10'; future tense for past date requires contracting authority follow-up. Budget EUR1,518,566 incl VAT. AMIF/SO2/2026/15 award to CARDET budget EUR279,929.87 documented separately.
Correct classification: construction contract signing unverified; AMIF signed grant not open tender
Sources:
- https://www.gov.cy/moi-districtadm/documents/ypografi-tis-symvasis-kataskeyis-toy-ergoy-polydynamo-kentro-gia-paidia-stin-koinotita-apaisias-stis-10-noemvrioy-2026/
- https://www.gov.cy/moi-eufundsdirectorate/mi-katigoriopoiimeno/ananeosi-ergoy-mathimata-ellinikon-se-anilikoys-ypikooys-triton-choron/

### DK — 덴마크 | SOURCE_SPOTCHECKED_WAIT_CLAUDE_QA
Latest current public record: 2026-10-30
Facts: 2026-11-27 Social og Boligstyrelsen thematic-analysis AI tool 10 licenses DKK375,000 ex VAT, deadline interest 2026-12-07 10:00 CET. Grøn Trepart DKK13.3m result awarded Forte Advice (signed 2026-10-28).
Correct classification: interest request due 2026-12-07 10:00 CET; separate awarded contract
Sources:
- https://udbud.dk/detaljevisning?noticeId=39c44ca3-d827-4c91-8c9d-8389a50f17a1&noticeVersion=01
- https://udbud.dk/detaljevisning?noticeId=af1e5805-6aee-42f5-b2cb-22c9e972cb6f&noticePublicationNumber=00824837-2026&noticeVersion=01

### EG — 이집트 | SOURCE_SPOTCHECKED_WAIT_CLAUDE_QA
Latest current public record: 2026-10-30
Facts: 2026-11-01 WB phase II DPF USD1bn financing agreement, approved May; 2026-11-02 IFAD partnership with USD470,000 SSTC grant; 2026-11-26 unified economic-entities platform proposed 2027 launch.
Correct classification: development financing and grant not open tender
Sources:
- https://sis.gov.eg/en/media-center/news/fm-signs-1-billion-financing-agreement-with-world-bank/
- https://sis.gov.eg/en/media-center/news/egypt-ifad-sign-two-agreements-to-support-agricultural-rural-development/
- https://sis.gov.eg/en/media-center/news/egypt-to-launch-unified-digital-platform-for-economic-entities-in-2027/

### FI — 핀란드 | TWO_PRIMARY_SOURCES_RESEARCH_ONLY
Latest current public record: 2026-10-30
Facts: 2026-11-17 Business Finland advanced nuclear solutions growth project; 2026-11-19 government amendments to 2027 budget proposal.
Correct classification: growth project and proposed 2027 budget, no open tender confirmed
Sources:
- https://www.businessfinland.fi/en/whats-new/news/2026/Business-Finland-launches-a-growth-project-to-accelerate-advanced-nuclear-solutions/
- https://valtioneuvosto.fi/en/-/government-proposes-amendments-to-2027-budget-proposal

### IE — 아일랜드 | TWO_PRIMARY_SOURCES_RESEARCH_ONLY
Latest current public record: 2026-10-30
Facts: 2026-10-07 2027 Enterprise budget EUR1.3485bn; 2026-11-16 Finance Ireland opened applications under expanded SBCI Growth and Sustainability Loan Scheme.
Correct classification: budget allocation and SME loans, not bids or grants
Sources:
- https://www.enterprise.gov.ie/en/news-and-events/department-news/2026/october/20261007.html
- https://www.sbci.gov.ie/news/finance-ireland-opens-for-applications-under-expanded-growth-and-sustainability-loan-scheme

### IL — 이스라엘 | TWO_PRIMARY_SOURCES_RESEARCH_ONLY
Latest current public record: 2026-10-30
Facts: 2026-11-11 government national critical minerals programme; 2027 national applied-research pre-proposals closed 2026-11-18 (researchers) / 2026-11-25 (institutions).
Correct classification: applied-research deadline already expired and mineral-policy announcement not a tender
Sources:
- https://www.gov.il/en/pages/government-of-israel-approves-fm-sa-ar-s-proposal-for-a-national-critical-minerals-program-11-nov-2026
- https://www.gov.il/en/pages/call-for-proposals27

### IQ — 이라크 | TWO_PRIMARY_SOURCES_RESEARCH_ONLY
Latest current public record: 2026-10-30
Facts: 2026-11-26 NIC engineering designs for 5 of planned 15 modern cities; 2026-11-13 NIC TotalEnergies Basra solar license amended following financial close.
Correct classification: project preparation / investment license adjustment, no new open bid confirmed
Sources:
- https://investpromo.gov.iq/nic-completes-site-selection-for-five-major-modern-cities-under-plan-to-build-15-cities-across-iraq/
- https://investpromo.gov.iq/national-investment-commission-announces-amendment-to-totalenergies-solar-project-licence-following-financial-close/

### JM — 자메이카 | TWO_PRIMARY_SOURCES_RESEARCH_ONLY
Latest current public record: 2026-10-30
Facts: 2026-10-27 Holness national reconstruction administration reform (OPM published Oct28); 2026-11-21 National Works Agency road rehabilitation on Great River corridor within SPARK programme, source states 400m dollars (currency unit confirm).
Correct classification: public-sector hurricane recovery + ongoing road works; no new open tender confirmed
Sources:
- https://opm.gov.jm/prime-minister-announces-major-public-sector-reforms/
- https://nwa.gov.jm/news/great-river-section-of-the-north-coast-highway-to-be-reduced-to-single-lane-access/

### KR — 대한민국 | TWO_PRIMARY_SPECIFIC_NOTICE_URLS_RESEARCH_ONLY
Latest current public record: 2026-10-30
Facts: 2026-11-27 Gumi SME facility financing notice PBLN_000000000128167, application 2026-12-01..12-07; 2026-11-25 Seoul Middle East logistics cost support additional recruitment PBLN_000000000128124, application 2026-11-25..12-31; local eligibility must be checked.
Correct classification: actual open applications; business support funding not procurement tenders
Sources:
- https://bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000128167
- https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_000000000128124

## Ordered country queue — source JSON preserved; verification is NOT implied
| # | ISO | 국가 | last updated | days old at Dec 2 | metadata | review |
|---:|---|---|---|---:|---|---|
| 1 | BE | 벨기에 | 2026-10-30 | 33 | STALE_15_PLUS | SOURCE_SPOTCHECKED_AND_TRANSLATIONS_REVIEW_ONLY |
| 2 | BN | 브루나이 | 2026-10-30 | 33 | STALE_15_PLUS | SOURCE_LINK_FIXED_WAIT_CLAUDE_QA |
| 3 | CO | 콜롬비아 | 2026-10-30 | 33 | STALE_15_PLUS | SOURCE_SPOTCHECKED_WAIT_CLAUDE_QA |
| 4 | CY | 키프로스 | 2026-10-30 | 33 | STALE_15_PLUS | PUBLISH_HOLD_CHRONOLOGY |
| 5 | DK | 덴마크 | 2026-10-30 | 33 | STALE_15_PLUS | SOURCE_SPOTCHECKED_WAIT_CLAUDE_QA |
| 6 | EG | 이집트 | 2026-10-30 | 33 | STALE_15_PLUS | SOURCE_SPOTCHECKED_WAIT_CLAUDE_QA |
| 7 | FI | 핀란드 | 2026-10-30 | 33 | STALE_15_PLUS | TWO_PRIMARY_SOURCES_RESEARCH_ONLY |
| 8 | IE | 아일랜드 | 2026-10-30 | 33 | STALE_15_PLUS | TWO_PRIMARY_SOURCES_RESEARCH_ONLY |
| 9 | IL | 이스라엘 | 2026-10-30 | 33 | STALE_15_PLUS | TWO_PRIMARY_SOURCES_RESEARCH_ONLY |
| 10 | IQ | 이라크 | 2026-10-30 | 33 | STALE_15_PLUS | TWO_PRIMARY_SOURCES_RESEARCH_ONLY |
| 11 | JM | 자메이카 | 2026-10-30 | 33 | STALE_15_PLUS | TWO_PRIMARY_SOURCES_RESEARCH_ONLY |
| 12 | KR | 대한민국 | 2026-10-30 | 33 | STALE_15_PLUS | TWO_PRIMARY_SPECIFIC_NOTICE_URLS_RESEARCH_ONLY |
| 13 | LA | 라오스 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 14 | MT | 몰타 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 15 | NA | 나미비아 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 16 | NO | 노르웨이 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 17 | OM | 오만 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 18 | PE | 페루 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 19 | PG | 파푸아뉴기니 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 20 | RO | 루마니아 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 21 | RU | 러시아 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 22 | RW | 르완다 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 23 | SK | 슬로바키아 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 24 | UA | 우크라이나 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 25 | UG | 우간다 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 26 | ZM | 잠비아 | 2026-10-30 | 33 | STALE_15_PLUS | UNREVIEWED |
| 27 | SE | 스웨덴 | 2026-10-31 | 32 | STALE_15_PLUS | UNREVIEWED |
| 28 | AO | 앙골라 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 29 | AZ | 아제르바이잔 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 30 | BB | 바베이도스 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 31 | BG | 불가리아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 32 | BH | 바레인 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 33 | BS | 바하마 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 34 | CI | 코트디부아르 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 35 | CR | 코스타리카 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 36 | EC | 에콰도르 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 37 | EE | 에스토니아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 38 | GR | 그리스 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 39 | GT | 과테말라 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 40 | GY | 가이아나 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 41 | HR | 크로아티아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 42 | JO | 요르단 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 43 | KG | 키르기스스탄 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 44 | LT | 리투아니아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 45 | LU | 룩셈부르크 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 46 | LV | 라트비아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 47 | MV | 몰디브 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 48 | MW | 말라위 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 49 | NP | 네팔 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 50 | PA | 파나마 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 51 | PT | 포르투갈 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 52 | PY | 파라과이 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 53 | RS | 세르비아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 54 | SC | 세이셸 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 55 | SI | 슬로베니아 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 56 | SL | 시에라리온 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 57 | SN | 세네갈 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 58 | TJ | 타지키스탄 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 59 | TT | 트리니다드 토바고 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 60 | UY | 우루과이 | 2026-11-07 | 25 | STALE_15_PLUS | UNREVIEWED |
| 61 | AD | 안도라 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 62 | AF | 아프가니스탄 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 63 | AG | 앤티가 바부다 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 64 | AL | 알바니아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 65 | AM | 아르메니아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 66 | BA | 보스니아 헤르체고비나 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 67 | BF | 부르키나파소 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 68 | BJ | 베냉 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 69 | BO | 볼리비아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 70 | BT | 부탄 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 71 | BY | 벨라루스 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 72 | BZ | 벨리즈 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 73 | CF | 중앙 아프리카 공화국 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 74 | CG | 콩고-브라자빌 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 75 | CM | 카메룬 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 76 | CU | 쿠바 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 77 | CV | 카보베르데 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 78 | DJ | 지부티 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 79 | DM | 도미니카 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 80 | DO | 도미니카 공화국 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 81 | ER | 에리트리아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 82 | FJ | 피지 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 83 | FM | 미크로네시아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 84 | GA | 가봉 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 85 | GD | 그레나다 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 86 | GM | 감비아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 87 | GN | 기니 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 88 | GQ | 적도 기니 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 89 | GW | 기니비사우 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 90 | HN | 온두라스 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 91 | HT | 아이티 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 92 | IN | 인도 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 93 | IR | 이란 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 94 | IS | 아이슬란드 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 95 | KH | 캄보디아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 96 | KI | 키리바시 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 97 | KM | 코모로 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 98 | KN | 세인트키츠 네비스 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 99 | KP | 북한 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 100 | KZ | 카자흐스탄 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 101 | LB | 레바논 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 102 | LC | 세인트루시아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 103 | LI | 리히텐슈타인 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 104 | LK | 스리랑카 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 105 | LR | 라이베리아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 106 | LS | 레소토 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 107 | LY | 리비아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 108 | MA | 모로코 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 109 | MC | 모나코 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 110 | MD | 몰도바 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 111 | ME | 몬테네그로 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 112 | MG | 마다가스카르 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 113 | MH | 마셜 제도 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 114 | MK | 북마케도니아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 115 | ML | 말리 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 116 | MM | 미얀마 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 117 | MN | 몽골 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 118 | MR | 모리타니 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 119 | MU | 모리셔스 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 120 | NE | 니제르 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 121 | NI | 니카라과 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 122 | NR | 나우루 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 123 | PW | 팔라우 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 124 | QA | 카타르 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 125 | SA | 사우디아라비아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 126 | SB | 솔로몬 제도 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 127 | SD | 수단 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 128 | SM | 산마리노 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 129 | SO | 소말리아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 130 | SR | 수리남 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 131 | SS | 남수단 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 132 | ST | 상투메 프린시페 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 133 | SV | 엘살바도르 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 134 | SY | 시리아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 135 | SZ | 에스와티니 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 136 | TD | 차드 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 137 | TG | 토고 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 138 | TL | 동티모르 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 139 | TM | 투르크메니스탄 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 140 | TN | 튀니지 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 141 | TO | 통가 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 142 | TV | 투발루 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 143 | VC | 세인트빈센트그레나딘 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 144 | VE | 베네수엘라 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 145 | VU | 바누아투 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 146 | WS | 사모아 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 147 | YE | 예멘 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 148 | ZW | 짐바브웨 | 2026-11-14 | 18 | STALE_15_PLUS | UNREVIEWED |
| 149 | AU | 오스트레일리아 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 150 | BD | 방글라데시 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 151 | BI | 부룬디 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 152 | BR | 브라질 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 153 | CA | 캐나다 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 154 | CD | 콩고-킨샤사 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 155 | CL | 칠레 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 156 | CN | 중국 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 157 | CZ | 체코 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 158 | DE | 독일 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 159 | ES | 스페인 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 160 | ET | 에티오피아 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 161 | FR | 프랑스 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 162 | GE | 조지아 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 163 | MZ | 모잠비크 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 164 | UZ | 우즈베키스탄 | 2026-11-15 | 17 | STALE_15_PLUS | UNREVIEWED |
| 165 | GB | 영국 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 166 | GH | 가나 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 167 | HU | 헝가리 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 168 | ID | 인도네시아 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 169 | IT | 이탈리아 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 170 | JP | 일본 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 171 | KE | 케냐 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 172 | KW | 쿠웨이트 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 173 | NZ | 뉴질랜드 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 174 | US | 미국 | 2026-11-16 | 16 | STALE_15_PLUS | UNREVIEWED |
| 175 | MX | 멕시코 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 176 | MY | 말레이시아 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 177 | NG | 나이지리아 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 178 | NL | 네덜란드 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 179 | PH | 필리핀 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 180 | PK | 파키스탄 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 181 | PL | 폴란드 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 182 | SG | 싱가포르 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 183 | TH | 태국 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 184 | TZ | 탄자니아 | 2026-11-17 | 15 | STALE_15_PLUS | UNREVIEWED |
| 185 | AE | 아랍에미리트 | 2026-11-22 | 10 | STALE_7_TO_14 | UNREVIEWED |
| 186 | DZ | 알제리 | 2026-11-29 | 3 | UPDATED_WITHIN_6D | UNREVIEWED |
| 187 | TR | 튀르키예 | 2026-11-29 | 3 | UPDATED_WITHIN_6D | UNREVIEWED |
| 188 | VN | 베트남 | 2026-11-29 | 3 | UPDATED_WITHIN_6D | UNREVIEWED |
| 189 | ZA | 남아프리카 | 2026-11-29 | 3 | UPDATED_WITHIN_6D | UNREVIEWED |
| 190 | AR | 아르헨티나 | 2026-12-01 | 1 | UPDATED_WITHIN_6D | UNREVIEWED |
| 191 | AT | 오스트리아 | 2026-12-01 | 1 | UPDATED_WITHIN_6D | UNREVIEWED |
| 192 | BW | 보츠와나 | 2026-12-01 | 1 | UPDATED_WITHIN_6D | UNREVIEWED |
| 193 | CH | 스위스 | 2026-12-01 | 1 | UPDATED_WITHIN_6D | UNREVIEWED |

## Ordered special/autonomous region queue (not part of 193 country denominator)
| # | Region | last updated | days old | review |
|---:|---|---|---:|---|
| 1 | PH-BARMM | 2026-10-31 | 32 | STALE_15_PLUS |
| 2 | CN-MO | 2026-11-14 | 18 | STALE_15_PLUS |
| 3 | DK-FO | 2026-11-14 | 18 | STALE_15_PLUS |
| 4 | DK-GL | 2026-11-14 | 18 | STALE_15_PLUS |
| 5 | ES-CT | 2026-11-14 | 18 | STALE_15_PLUS |
| 6 | ES-PV | 2026-11-14 | 18 | STALE_15_PLUS |
| 7 | FI-AX | 2026-11-14 | 18 | STALE_15_PLUS |
| 8 | FR-NC | 2026-11-14 | 18 | STALE_15_PLUS |
| 9 | GB-NIR | 2026-11-14 | 18 | STALE_15_PLUS |
| 10 | GB-SCT | 2026-11-14 | 18 | STALE_15_PLUS |
| 11 | GB-WLS | 2026-11-14 | 18 | STALE_15_PLUS |
| 12 | ID-AC | 2026-11-14 | 18 | STALE_15_PLUS |
| 13 | ID-PP | 2026-11-14 | 18 | STALE_15_PLUS |
| 14 | IQ-KRI | 2026-11-14 | 18 | STALE_15_PLUS |
| 15 | MY-SBH | 2026-11-14 | 18 | STALE_15_PLUS |
| 16 | MY-SWK | 2026-11-14 | 18 | STALE_15_PLUS |
| 17 | PG-NSB | 2026-11-14 | 18 | STALE_15_PLUS |
| 18 | PT-20 | 2026-11-14 | 18 | STALE_15_PLUS |
| 19 | PT-30 | 2026-11-14 | 18 | STALE_15_PLUS |
| 20 | SO-SL | 2026-11-14 | 18 | STALE_15_PLUS |
| 21 | TZ-ZAN | 2026-11-14 | 18 | STALE_15_PLUS |
| 22 | US-PR | 2026-11-14 | 18 | STALE_15_PLUS |
| 23 | CN-HK | 2026-12-01 | 1 | UPDATED_WITHIN_6D |

## Source quality / next acceptance requirements
1. **Six-country corrective intake:** `review_only/GPT_DAILY_20261202_2_CORRECTED_CLAUDE_REVIEW_ONLY.txt` is preserved as an actual plain text JSON artifact with the original `country.tr` 5-locale structure. BN MOH generic basis repaired to individual RFQ. CY KO/EN and 5 locale summaries/biz-why rewritten to remove falsely confirmed signature.
2. Current stage is **SOURCE-SPOTCHECK / QA PENDING**, not formal source-original opens for every line. For CY, contracting authority must resolve date contradiction; until then CY publication HOLD.
3. FI/IE/IL/IQ/JM/KR have two candidate first-party pages each, **not yet translated or run through full country QA**. Even official project funding often is not a currently open procurement notice.
4. Do not treat official source discovery as ChatGPT-available real-time availability, and do not imply that 12 countries were published. **New country published count in this review = 0**.
5. Need Claude formal QA, branch/source review gate, `data`/`live` readback, and public 7-language browser verification after authorized publication. 193+23 inventory protection from `tools/check_country_release_parity.py` does not validate factual accuracy.

**GitHub main reports:** PR #443 country pipeline remains draft/unmerged; source roster input from Drive 03. **No paid API, auto top-up, auth, billing, DNS or customer data changes here.**
