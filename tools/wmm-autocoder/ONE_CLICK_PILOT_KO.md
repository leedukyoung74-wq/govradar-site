# WMM 실기기 첫 시험 — 한 번 클릭하기

**검토용 프로그램이며, 실제 PC에서 아직 검증되지 않았습니다.** 기존 WMM TURNKEY 또는 다른 AutoCoder 실행기를 먼저 정상 종료하고, 최신 GitHub Actions 검토용 ZIP을 받은 다음 파일별 SHA-256 무결성을 확인하십시오.

압축을 푼 폴더에서 `ONE_CLICK_REAL_PILOT_AND_EVIDENCE.cmd`를 **사용자가 직접 선택해 실행**하면 다음 단계가 순서대로 진행됩니다.

1. 압축 해제된 48개 내부 파일의 등록 해시 검사. 불일치 시 즉시 종료합니다.
2. Windows Python, Git, Ollama 및 기존 WMM 예약 작업 충돌 검사. 기존 GOV RADAR Git 저장소 경로가 없으면 선택을 요청할 수 있습니다.
3. 필요한 경우 **무료 Ollama 코딩/검토 모델** 다운로드. 인터넷 접속과 PC 디스크 공간이 필요하지만 외부 유료 AI API를 호출하지 않습니다.
4. 승인된 GitHub Issue **#487 한 건만** 실제 두 로컬 모델로 실행하고, 별도 로컬 Git 작업공간의 커밋을 재감사합니다. 다른 대기 업무나 운영 홈페이지는 변경하지 않습니다.
5. 성공한 경우에만 `EXPORT_FIRST_PILOT_EVIDENCE.cmd` 실행. 개인정보를 최소화한 `WMM_FIRST_PILOT_RECEIPT.json`을 로컬 PC에 저장합니다.

**실패 처리:** 각 단계에서 오류가 나면 즉시 보류하고 다음 단계로 넘어가지 않습니다. 이 파일은 Windows 시작 프로그램이나 예약 작업을 만들지 않고, 원격 Git push/merge 또는 사이트 배포를 하지 않습니다.

**증빙 위치:** `%LOCALAPPDATA%\WMM\LocalAutoCoder\exports\WMM_FIRST_PILOT_RECEIPT.json` 이 파일만 사용자가 선택해서 대화에 첨부할 수 있습니다. 원본 소스코드, 비밀키, 전체 로그는 보내지 마십시오.

**중요한 한계:** 증빙은 로컬 기록 간 일치 여부를 표시합니다. 그것만으로 모델 자체의 신원을 암호학적으로 증명하지 않으며, 사용자 PC를 원격으로 확인하거나 24시간 무인 운용을 보증하지 않습니다.
