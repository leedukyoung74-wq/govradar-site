# WMM 첫 실기기 자동코딩 증빙 생성기 (검토용, 운영 배포 금지)

GitHub #487 첫 코딩 검증을 실제 Windows PC에서 실행한 뒤, 최신 WMM AutoCoder 폴더의 `EXPORT_FIRST_PILOT_EVIDENCE.cmd`를 실행합니다. 이 기능은 먼저 패키지 파일 해시를 검사하고, 로컬 Ollama 코더·검토자 호출 기록, 로컬 모델 진단 기록, Git 커밋 감사를 함께 확인합니다. 자동 코딩을 새로 실행하거나 운영 사이트에 게시하지 않습니다.

성공(로컬 증빙만 준비): `%LOCALAPPDATA%\WMM\LocalAutoCoder\exports\WMM_FIRST_PILOT_RECEIPT.json` 파일이 만들어지며 `status=LOCAL_PILOT_RECEIPT_READY_UNATTESTED`로 기록됩니다. 해당 JSON을 이 대화에 첨부하면 GPT가 기록을 검수할 수 있습니다. 실패할 경우 HOLD 상태와 코드가 기록되며, 성공처럼 보고하지 않습니다.

**개인정보 최소화:** 원본 소스코드, 코드 diff, Windows 사용자 경로, GitHub 인증정보, 보고서 원문, 프롬프트 등은 내보내지 않습니다. 모델 이름, 저장된 커밋 SHA, 보고서 SHA-256 및 감사 상태만 포함합니다. **단, 이는 로컬 PC의 자기신고식 기록입니다.** 모델 신원 또는 원격 운영 상태의 암호학적 증명, 보안 격리, TURNKEY 중앙 큐 연결, 24시간 무인 운영을 보증하지 않습니다.

Windows PC에서 실제 검증을 시작하려면 먼저 패키지 무결성을 확인하고 `RUN_FIRST_REAL_AUTOCODE_TEST.cmd`로 #487 단일 작업을 실행하십시오. `EXPORT_FIRST_PILOT_EVIDENCE.cmd`는 그 이후에만 의미가 있습니다. 다른 TURNKEY/AutoCoder 작업을 동시에 실행하지 마십시오. 
