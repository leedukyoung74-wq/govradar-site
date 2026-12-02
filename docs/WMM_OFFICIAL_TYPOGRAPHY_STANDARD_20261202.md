# WMM 공통 서체 표준 — NEXON Lv1 Gothic (검토용, 2026-12-02)

## 범위와 승인 상태
사용자가 확정한 브랜드 서체 규칙. GOV RADAR, WMM 본사·기업 웹, GCSME Korea의 사용 승인 범위 내 콘텐츠, WMM 통합앱, 사업제안서, Word/PDF/Excel/PPT(16:9), 통계 대시보드, 홍보·영상·이미지에 적용. 기존 레이아웃/정보/결제/회원/DNS/수집 기능은 변경하지 않음. 본 파일은 *표준 문서이며 실제 폰트 파일 포함·웹 배포·CSS 수정은 아직 하지 않음.*

## 폰트 사용 기준
- Headings/important numbers: NEXON Lv1 Gothic Bold (weight 700)
- Body/tables/navigation/buttons: NEXON Lv1 Gothic Regular (weight 400)
- Captions/footnotes/secondary: NEXON Lv1 Gothic Light (weight 300)
- Font family 이름은 실제 라이선스 허용 폰트 파일의 internal family/weight 메타데이터와 일치시키고, Light/Regular/Bold 실제 파일이 없으면 브라우저 합성체가 브랜드 검수를 통과했다고 판단하지 않음.
- 원형 WMM 로고/기존 이미지는 재합성하지 않으며 원본 그대로 보존.
- 한국어+영어 적용. ES/FR/VI/ID 라틴 문자에서 글리프 존재/악센트 지원 확인. AR 등 지원하지 않는 스크립트는 적절한 검증된 아랍어 대체 폰트 사용. 긴 텍스트로 CTA·표가 넘치면 번역/레이아웃 병행 수정.

## 웹 구현 계약 (유효한 배포 라이선스/파일 확보 후에만)
1. 공식 제공처에서 라이선스(웹 임베딩, 재배포, 수정, 상업적 사용)를 직접 확인한다. 인터넷 불명의 폰트 파일/타사 CSS/CDN을 무단 복사하지 않는다. 현재 이 PR에는 폰트 바이너리를 넣지 않는다.
2. 자체 호스팅 `woff2` 리소스를 각 weight 300/400/700에 명시적 `@font-face`로 매핑하고 `font-display:swap`, 올바른 MIME, 캐시, CORS와 글리프 지원범위를 검증한다.
3. 전역 font token 예시:
   `--wmm-font-ko: "NEXON Lv1 Gothic", "Malgun Gothic", sans-serif;`
   `--wmm-font-ar: "Noto Sans Arabic", Tahoma, sans-serif;`
   `--wmm-font-body-weight:400;` `--wmm-font-caption-weight:300;` `--wmm-font-heading-weight:700;`
   실제 적용은 기존 css specificity, body/html, input/button/select/textarea, svg labels, chart labels, print CSS, mobile nav 및 RTL 검사 후 수행.
4. 숫자·마감일·통화·국가명·데이터 콘텐츠는 서체 변경만으로 건드리지 않는다. 가독성을 위해 무조건 letter-spacing 변경하지 않는다.
5. KO/EN/ES/FR/AR/VI/ID의 화면 320/375/768/1440px, Windows Edge/Chrome, Mac Safari, 모바일 브라우저에서 측정. 폰트 404·FOUT·overflow·CLS/성능 회귀·PDF/인쇄 누락을 증빙한다.
6. 웹 폰트가 준비되지 않으면 fallback 유지 및 사이트를 파손하지 않는다. 외부로 폰트 파일 자체 배포 금지(사용권 확인 전).

## 문서/오피스 계약
- Word: Heading styles 700, Normal 400, Caption/Footnote 300; 문서에 글꼴 지정, 설치하지 않은 수신자를 위한 PDF 함께 제작.
- PPT 16:9: 마스터 슬라이드 및 표/도형/차트까지 700/400/300 적용; 텍스트 잘림/줄바꿈 재검수.
- Excel/Sheets: 셀·헤더·차트 레이블에 폰트 우선 적용, 숫자서식·수식 보존.
- PDF: 폰트 임베딩 허용 여부 확인 및 한글 추출·검색·인쇄 테스트.
- 이미지/영상: 브랜드 스타일 일치. 실제 글꼴 이용권과 제작환경 지원 여부 확인.
- 기관 제출 고정 양식에 지정된 글꼴은 제출기관 요구를 우선한다.

## 릴리스/검수 체크
- [ ] GOV RADAR repo src/live의 CSS entry point 및 font-family 선언 검색
- [ ] WMM 웹 저장소 및 GCSME 웹 코드의 해당 페이지/컴포넌트 목록 확보
- [ ] 공식 제공처 라이선스/파일/내장 font family 이름 검증
- [ ] 공통 스타일 토큰·폰트 자원 배포 후보 작성 (별도 PR)
- [ ] 7개 언어·RTL·폼·테이블·지도·챠트·print 시각 회귀
- [ ] 모바일/데스크톱 스크린샷과 동작검사, 실제 CDN/CSS/font 네트워크 readback
- [ ] 독립 리뷰 후 공개 운영 배포, 배포 이후에도 반영 검증

## P0 작업과의 의존관계
GOV RADAR 품질/재난/국가 수집 PR #452 #455 #462, 통합검수 #471을 우회하지 않는다. 폰트 작업이 데이터 정합성·배포 순서를 변경하지 않는다. 무료 우선·유료 API/자동 충전 금지.
