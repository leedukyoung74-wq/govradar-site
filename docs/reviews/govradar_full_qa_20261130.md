# GOV RADAR 전사업 P0/P1 감사 — 2026-11-30

운영 사이트 변경 없음. 이 문서는 **원본 GitHub Actions 실행 로그**와 공개 홈페이지 스냅샷 기반의 실측 감사다. 공개 사실 중 시간이 민감한 전쟁·사이버 사건은 이 보고서 자체가 사실 확인한 것이 아니며, 별도 공식출처 재검증 전 확정 게시하지 않는다.

## P0 / 실측 실패
1. 2026-11-30 11:44 UTC, [hourly operations watch failure](https://github.com/leedukyoung74-wq/govradar-site/actions/runs/46412039343). 작업 내 Schedule coverage 보고서: USGS 5분 주기 이상적 288회 중 관측 3회, 마지막 경과 453.8분, 최대 간격 357.8분. NWS/CISA 15분 주기 이상적 96회 중 관측 3회, 마지막 경과 115.2분, 최대 간격 530.7분. **예약 이벤트 간격 증거**이며, 이 숫자만으로 공식 데이터가 오래됐다고 단정하지 않는다.
2. 동일 run의 public source truth: 620개 수동 기회 아이디어 중 원문 URL 포함 0, 날짜 포함 145, 스냅샷 2026-11-09. 원문 증거 없는 아이디어를 '현재 발주 중'으로 표시 금지. 193개 국가 중 120개 done, 23개 특별지역 중 1개 done. 전체 193/23 실수집 완료 아님.
3. 위 run 공개 입찰 1,175건 중 검색수준 1,099, 부분 55, 완전 검증 21. 30시간 이내 피드 갱신과 공고 개별 확인은 서로 다름. KONEPS는 공개 source status 미포함, DAPA 현재 확인 0건.
4. [Price/source release failure](https://github.com/leedukyoung74-wq/govradar-site/actions/runs/46392544783) (2026-11-30 09:39 UTC, branch live): 39 경로의 정적 검수에서 **다국어 월간 요금 표시 누락 조건 22건** 및 KO/EN/AR 가격 페이지 **VAT 표기 조건 3건**. *이것은 특정 정적 문자열의 부재로 판단한 실패*이며, 실제 사이트 가격 자체가 틀렸는지는 별도로 표현/언어/단위 대조 필요. 정적 검수가 실패했으므로 이 run은 공개 GET 실검사까지 진행되지 않았다. 가격 변경 금지, 표기 정규화와 다국어 QA 필요.
5. 공개 사이트 크롤링에서 KO/EN/VI/FR/ID 일부 home briefing 'updated 2026-11-09' 잔존 (2026-11-30 기준 21일 경과). 같은 페이지의 최신 데이터 feed 시간과 **인간 편집 해설 날짜를 분리**해야 한다. 현재의 전쟁·분쟁·피해자 수에 관한 구체적 서술은 공식 발표/독립 출처 교차QA 전 자동 덮어쓰기 금지.

## 경고/진행 가능
6. [Official recovery success run](https://github.com/leedukyoung74-wq/govradar-site/actions/runs/46416028252): 실행은 SUCCESS지만 due-check 결과 USGS=false, nws_cisa=false라 실제 recover jobs는 SKIPPED. 성공=해당 분기에서 수집했다는 뜻이 아님.
7. 7개 언어 홈페이지 GET smoke: 7개 HTTP 200, HTML lang PASS. 실제 모바일 렌더·로그인·결제·회원신청 POST·접근권한 미검증.
8. CI의 P0 다국어 source QA와 customer intake, API, 보안, 지역·입찰 출처 검수는 각각 분리돼 있으므로 전체 사이트 DONE이라고 통합하지 말 것.

## 이 PR이 실제로 추가하는 코드
- `ops/wmm_public_briefing_freshness.py`: 7개 공개 언어별 GET-only 해설 날짜 추출, 48시간 초과 STALE, 날짜 미해석 UNKNOWN, 접속 실패 FETCH_FAILED, 미래 일자 INVALID, 실제 feed freshness/news accuracy까지 검증한 척하지 않는 상세 JSON.
- `ops/tests/test_wmm_public_briefing_freshness.py`: 7개 단위 테스트 (로컬 7/7 PASS). 배포/cron/결제/고객 접근 변경 없음.
- 브리핑 표기 방식이 언어마다 다르면 UNKNOWN 표기하고 후속 로캘별 표현 정규화 테스트 필요. 시점별 국제정세 해설의 '오래됨'을 자동 탐지하는 것과 사실 검증은 별도 단계.

## 이어서 처리할 운영 P0
- 예약 불일치: GitHub Actions best-effort cron으로 5분 고정 SLA 약속 금지. 원본 USGS/NWS/CISA의 `last_ok`와 공개 data branch/홈페이지 표시 시점을 계층별로 분리해 연속 운영 감시.
- 620 수동 아이디어의 사실/원문 출처 확보 전 미검증 기회 노출 차단 또는 '조사 아이디어' 라벨. 1,175개 입찰을 검증 수준별로 분리, 'full'만 확정 원문 근거 표시.
- KONEPS, DAPA, SAM.gov 라이브 원본 연결 수준 별도 QA. API 키는 로그/코드 포함 금지.
- KO/EN/ES/FR/AR/VI/ID M1 월 20,000 KRW·연 200,000 KRW(VAT 별도), 해외 USD20/200 및 표시 기준 계약과 일치 여부·실결제 OFF 검사.
- 본문 본사 공식 기관의 제휴·후원·확정 협약을 암시하지 않음; 7개 언어, 모바일, Lighthouse, 지도, 버튼, 고객 문의 개인정보/동의, 회원 권한 검수.
- 대표 승인 전 운영 PR 머지/배포/회원·결제 DB 변경하지 않음.
