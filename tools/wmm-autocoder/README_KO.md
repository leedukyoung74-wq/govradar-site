# WMM Local AI AutoCoder v0.15.1 — Windows 감독자 프로세스 보호 검토본

이 버전은 감독자 비정상 종료 뒤 Python 하위 프로세스가 남는 위험을 줄이기 위해 Windows Job Object 기반 보호를 추가했습니다. JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE를 사용하지만 Popen 직후 Job에 넣는 매우 짧은 연결 경쟁 구간이 있으며, 그 경우 이전 `WORKER_LAUNCH_INTENT` 기록으로 중복 실행을 차단합니다. GitHub Windows 합성 프로세스 검증이 통과하기 전에는 검토본만 사용하십시오.

**운영 배포·자동 병합 금지. 실기기 Ollama, TURNKEY 중앙 큐 통합 및 24시간 무인운영은 미검증.**

---

# WMM Local AutoCoder v0.14.3 — 재시작 전 영구 기록 검토본

**소스·테스트 검토용, 운영 배포 금지.** v0.14.3은 하위 프로세스를 만들기 전에 `WORKER_LAUNCH_INTENT`를 디스크에 기록해, 프로세스 시작과 활성 상태 기록 사이의 비정상 중단 시 다음 Windows 로그인에서 중복 실행하지 않도록 합니다. 이전 보류는 사용자 확인 없이 해제하지 않으며 작업을 재생하지 않습니다. 사용자 PC의 Ollama 실기기 시험 및 TURNKEY 중앙 큐 연결은 여전히 미검증입니다.

---

# v0.10.2 검토용 모델 상세정보 검사

추론 전 두 모델의 로컬 매니페스트 해시, 서로 다른 해시 여부, GGUF 및 모델 계열, Apache 라이선스 문구, 원격 모델 표시를 검사합니다. 추론 후 모델명과 해시 변경을 검사합니다. 서버 보고 메타데이터 선별일 뿐 공식 원본 인증, 오프라인 설정, 상업용 승인 또는 성능 검증이 아닙니다. 새 ZIP은 발행하지 않았습니다.

# v0.10.1 검토용 모델 전환 (운영 승인 전)

코딩 후보 qwen2.5-coder:1.5b, 교차검수 후보 granite3.3:2b. 기존 연구용 3B 조합은 새 실행기에서 허용하지 않습니다. 두 모델의 배포 라이선스 표시는 Apache 2.0이나 실제 설치 파일 출처·오프라인 설정·성능·상업용 승인 모두 미확인입니다. 기존 자동 시작 또는 업무 실행 금지 상태를 유지하며, 아래 v0.10 검사 기록은 이전 버전의 기록입니다. 새 ZIP은 아직 발행하지 않았습니다.

# WMM 로컬 AI 자동코딩 엔진 v0.10 (2026-12-03)

**검증 범위:** 이 패키지는 실제 Windows 실행용 코드입니다. 오프라인 단위·통합검사 성공과 사용자 PC의 실제 Ollama 추론 성공은 다릅니다. 운영 배포, 원격 Git push/merge, TURNKEY v0.24 네이티브 큐 연결은 하지 않았습니다.

## v0.10 — 실제 JavaScript 문법과 GitHub 수신 장애 대기열 보호

- **JavaScript 검수 결함 실제 재현·차단:** v0.9에서는 `function () {`처럼 문법이 틀린 JavaScript도 AI 리뷰어가 승인하면 `LOCAL_REVIEWED_STATIC_ONLY` 로컬 커밋이 만들어졌습니다. v0.10은 `.js` 파일 변경에 대해 설치된 **Node.js의 `node --check --input-type=module`** 정적 구문검사를 필수로 실행합니다. 검사는 Node 프로그램을 실행하지 않고 표준입력 코드만 파싱합니다. 명령 제한시간 20초, 환경변수 `NODE_OPTIONS`·`NODE_PATH`·API 키 전달 차단, 실패 시 코드/오류 내용 외부 노출 없이 작업 `HOLD`.
- **JS/TS/JSX 범위 정직한 표시:** Node.js가 없으면 JS 작업을 `JAVASCRIPT_PARSER_UNAVAILABLE`로 보류합니다. `.jsx`, `.ts`, `.tsx`는 검증된 파서가 아직 구축되지 않았으므로 `JSX_TYPESCRIPT_PARSER_NOT_CONFIGURED`로 보류합니다. `.html`, `.css`, `.md`는 파일 범위·diff 검사만 수행하며 완전 문법검사라고 보고하지 않습니다. 이는 안전을 위한 보수적 제한이며, 모든 프런트엔드 언어 자동코딩이 가능하다는 의미가 아닙니다.
- **GitHub 403/429/5xx 장애 시 기존 대기 작업 보존:** v0.9에서는 주기 GitHub 수신이 실패해도 이미 대기 중인 GH 작업을 선점해 live 승인검사 실패로 영구 HOLD할 수 있었습니다. 이제 GitHub 수신 상태가 `OK`일 때만 GH 작업을 선점합니다. 원격 장애 중에는 GH 작업의 state/attempts를 변경하지 않고, 독립 로컬 inbox 작업만 진행할 수 있습니다. 정상 수신으로 복구되면 다시 승인 검증 후 실행합니다.
- **예외 처리:** 승인 검증 자체가 실패한 작업은 기존대로 HOLD하며, 단지 원격이 장애라는 이유만으로 앞선 대기열 전체를 성공 또는 실패로 분류하지 않습니다.
- **테스트:** 기존 v0.9의 129건 + 신규 JavaScript parser/작업격리 8건 + GitHub 장애 중 대기 보호 7건 = **144/144 오프라인 테스트 PASS**. 실제 임시 Git commit 및 모의 GitHub/Ollama HTTP 검증 포함. Windows PowerShell과 실 PC Ollama 실행은 여전히 미검증입니다.

## 설치/사용 주의

1. 이전 v0.9 등 실행기를 먼저 종료하고 v0.10 압축 파일 하나만 사용하십시오.
2. 첫 GitHub #487 테스트는 **Python 파일**이므로 Node.js 없이도 가능합니다. 실기기 실행은 `RUN_FIRST_REAL_AUTOCODE_TEST.cmd`를 선택하십시오.
3. JavaScript 코딩이 필요하다면 Windows Node.js의 `node --version` 결과를 먼저 확인하십시오. TS/TSX/JSX는 현재 보류됩니다.
4. 실제 PC GitHub #487 보고서·로컬 Git commit을 확인할 때까지 **무인 자동코딩 실가동 성공**이라 보고할 수 없습니다. 기존 TURNKEY와 동시에 실행하지 마십시오.

---

# 이전 버전 기록: v0.9 (2026-12-03)

**현재 상태: Windows용 실제 실행 코드 패키지. v0.9의 테스트 수와 무결성 판정은 SELFTEST_RESULT.txt를 참조하십시오. 사용자 PC의 실제 Ollama 두 모델 호출·상시 운영 및 네이티브 TURNKEY v0.24 통합은 아직 검증되지 않았습니다.**



## v0.9 — 워커가 실제로 실행 중인지 OS 잠금으로 검증

- **허위 RUNNING 방지**: Windows 프로세스 ID는 재사용될 수 있고, Python 종료 후에도 과거 `health.json`에는 RUNNING이 남을 수 있습니다. v0.9 `health` 명령은 최근 heartbeat, 정확한 실행기 버전, GitHub 수신 상태와 함께 **OS 배타적 `worker.lock` 잠금이 실제 점유된 상태인지** 확인합니다. 잠금을 획득할 수 있으면 이미 다른 워커가 잡고 있지 않으므로 성공 판정을 차단합니다.
- **Windows 상태화면에도 적용**: `CHECK_AUTOCODER_STATUS.cmd`의 PowerShell 스크립트가 같은 Python `health` 검사를 호출해 정상 판정 전 OS 잠금을 확인합니다. Python/설정 경로가 없거나 확인이 실패하면 정상 표시는 하지 않습니다.
- **중복 실행 보호**: 기존 네이티브 TURNKEY 및 WMM 작업 스케줄러 진단 기능은 그대로 유지합니다. 이 검사로 완전한 24시간 운용이나 자동 설치를 입증할 수는 없습니다.
- **회귀검사**: 0.8의 120개 검사를 포함하여 기존 실행 잠금 중단 후의 허위정상 방지, 실행 잠금 획득·해제, 승인된 원격 상태, 버전 불일치, 손상된 잠금·PowerShell 소스 계약 등을 재검증했습니다. 실제 Windows PowerShell 실행은 사용자 PC에서 별도 확인이 필요합니다.
- **설치**: 기존 v0.8 실행기 프로세스를 정상 중지한 뒤 **v0.9 ZIP만** 풀고 `RUN_FIRST_REAL_AUTOCODE_TEST.cmd`로 GitHub #487 1건을 검증하십시오. 성공 후에만 `START_WMM_AUTOCODER.cmd`로 장기 수신을 시작하십시오. 사용자의 PC에 설치하거나 자동 시작시키는 작업은 아직 수행하지 않았습니다.
- **운영주의**: 소스 작성·독립 모델 리뷰·로컬 Git 커밋과 테스트가 모의 응답으로 통과한 것과, Windows PC의 실제 Ollama 모델 자동코딩을 실측한 것은 다릅니다. TURNKEY v0.24 네이티브 중앙큐 원본이 없으므로 통합은 계속 HOLD입니다. 원격 push/merge/deploy는 포함되지 않습니다.

## v0.8 — 오류가 나도 상태를 숨기지 않는 무인 워커 (2026-12-03)

- **GitHub 수신 재시도 제한**: 정상 시 4분 간격. 수신 오류가 계속되면 4·8·16·32·64분(최대 64분)으로 점차 늘리고, 한 번이라도 정상 수신하면 다시 4분으로 복귀합니다. 오류 중에는 작업이 정상 수신 중이라고 표시하지 않습니다. 로컬 inbox는 별도로 접수합니다.
- **정상 중지와 장애 종료 구분**: Ctrl+C로 정상 정지하면 health.json에 `STOPPED`, 예기치 못한 예외로 종료되면 `FAILED`와 예외 종류를 기록합니다. 이미 다른 워커가 실행 중이라 잠금 획득이 실패한 경우, 기존 워커의 health.json을 덮어쓰지 않습니다.
- **허위 정상 표시 차단**: Python `health` 및 Windows `CHECK_AUTOCODER_STATUS.cmd`에서 GitHub 연결이 설정된 경우 `remote_poll_status`가 `OK`가 아니면 상태 검사가 실패합니다. 단, 이 검사는 '워커와 GitHub 접수 상태'의 증거이지 AI 모델이 실제 코드를 작성했다는 증거는 아닙니다.
- **HTTP 진단**: GitHub 응답 403/429/502 등을 `GITHUB_HTTP_STATUS_NNN`으로 분류해 인증 문제·속도 제한 가능성·서버 오류를 구분하기 쉽도록 했습니다. 응답 본문이나 토큰은 로그에 저장하지 않습니다. HTTP 403만으로 원인을 확정할 수는 없습니다.
- **독립 검증**: Python `unittest` 120개 PASS(0 skip). 실제 임시 Git worktree, 모의 로컬 Ollama HTTP 및 장애·재시도·상태보고 회귀검사 포함. ZIP 재압축 해제/해시/재테스트 PASS는 배포 패키지 검수 단계에서 별도로 기록됩니다.
- **주의**: 이 환경에서 Windows PowerShell을 실제 실행할 수 없어 PowerShell 수정은 정적 계약 검사만 했습니다. 사용자 Windows PC 실제 Ollama 두 모델 응답, GitHub #487 자동코딩 커밋, TURNKEY native queue 연결, Windows 로그인 자동시작과 24시간 운용은 **아직 입증되지 않았습니다**.

**가장 빠른 실제 운영 검증**: 이전 버전을 모두 종료한 뒤 최신 v0.8 ZIP을 풀고 `RUN_FIRST_REAL_AUTOCODE_TEST.cmd`로 GitHub #487 1건만 시험하십시오. 정상 결과와 로컬 커밋 감사가 통과한 뒤 `START_WMM_AUTOCODER.cmd`로 실제 수신을 시작합니다. native TURNKEY가 이미 가동 중이면 이 별도 실행기를 동시에 켜지 마십시오. 새 예약작업/유료 API/원격 Git push/운영 배포는 포함되지 않습니다.

## 1. 무엇을 자동으로 수행하는가

이 패키지를 사용자 Windows PC에서 실행한 경우에 한하여 다음 순서로 작동합니다.

1. **GitHub Issue 자동수신**: 4분마다 `leedukyoung74-wq/govradar-site`의 사용자 계정이 작성한, 정확한 JSON 승인 지시 `[WMM-AUTOCODE]`를 읽습니다. 요청 변경 시 기존 대기 작업을 격리하고, 검증된 Issue만 작업 ID로 등록합니다. 기존 응답을 반복해서 조회하지 않도록 갱신 시각 커서를 저장합니다. **또는** 로컬 `inbox` 폴더의 JSON을 30초마다 확인합니다.
2. **단일 작업 실행**: SQLite 대기열에 등록하고 단일 실행 잠금으로 중복 로컬 워커를 막습니다. 비정상 종료로 `RUNNING`이 남으면 자동 성공 처리하지 않고 `HOLD_INTERRUPTED`로 분류합니다.
3. **로컬 코딩 모델**: Ollama의 `qwen2.5-coder:1.5b`를 `127.0.0.1:11434`로 호출하고 허용 파일에 대한 완전한 새 내용 JSON을 받습니다.
4. **Git 격리 작업**: 로컬 Git 저장소 `HEAD`에서 `wmm-auto/<작업 해시>` 독립 worktree를 만들고 최대 5개 지정 파일만 수정합니다. 운영 브랜치와 파일은 직접 변경하지 않습니다.
5. **독립 검토 모델**: `granite3.3:2b`가 변경 diff를 검토합니다. 거절·부적절한 JSON·미수정·범위 이탈·키 패턴은 HOLD합니다. 별도 모델을 사용하지만 보안 인증/독립 전문가 감사와 동일하지는 않습니다.
6. **검사·커밋**: Python 구문검사, `git diff --check`, 승인 변경 파일 범위, 테스트 전후 실제 바이트 일치 검사를 수행합니다. GitHub 지시는 작업 시작과 커밋 직전에 재확인합니다. 이후 **로컬 격리 브랜치에만 Git 커밋**합니다.
7. **증거 보고**: `health.json` 주기 보고서, `orders.sqlite` 상태, `reports/<작업ID>.json` 결과를 저장합니다. 실제 diff SHA, base SHA, commit SHA, 코더·검토자 호출 여부, 테스트 종류, 반려 이유를 구분합니다.

**자동으로 하지 않는 것**: 유료 모델 API, 비밀키 사용·관리, 운영 서버 배포, 원격 Git push, PR 자동 병합, Cloudflare/DNS 변경, 결제, 기존 Windows 작업 스케줄러 생성·변경, 성공하지 못한 작업의 임의 반복, 외부 메일·메시지 전송. 모델이 파일을 작성해도 운영 시스템에 자동 반영되지 않습니다.

## 2. 파일 이름과 역할

| 파일 | 용도 |
|---|---|
| `START_WMM_AUTOCODER.cmd` | 먼저 실행할 로컬 자동코딩 시작 파일. 활성 Windows CMD/PowerShell 창이 필요합니다. |
| `INSTALL_FREE_OLLAMA_MODELS.cmd` | 필요한 무료 로컬 Ollama 두 모델이 없을 때 설치. 다운로드에는 인터넷 연결이 필요합니다. |
| `RUN_SELF_TEST.cmd` | 패키지 자체의 Python 오프라인 회귀테스트 실행. |
| `CHECK_AUTOCODER_STATUS.cmd` | 로컬 heartbeat/큐 상태를 읽기 전용으로 표시. |
| `START_LOCAL_INBOX_ONLY.cmd` | GitHub API 없이 사용자가 만든 로컬 JSON만 접수. |
| `OPTIONAL_ENABLE_AT_LOGIN.cmd` | **사용자가 선택하여 실행할 때만**, Windows 로그인 시작 프로그램에 보이는 실행 바로가기를 하나 등록. 네이티브/기존 자동 코더 예약작업이 활성 상태면 중단. |
| `OPTIONAL_DISABLE_AT_LOGIN.cmd` | 위 로그인 바로가기를 삭제. 다른 예약작업은 건드리지 않습니다. |
| `tools/wmm_local_autocoder.py` | 본체. 표준 라이브러리만 사용. Python 3.10+ 요구. |
| `tests/test_*.py` | 실제 임시 Git 저장소를 사용하는 테스트 및 모의 HTTP 검증. |

## 3. 최초 실행 방법

1. Windows PC에 ZIP 파일을 압축 해제합니다. **기존 v0.1이 실행 중이면 먼저 종료**해야 합니다.
2. Python 3.10 이상, Git, Ollama를 설치·실행합니다. 설치가 이미 되어 있으면 새로 설치할 필요 없습니다.
3. `INSTALL_FREE_OLLAMA_MODELS.cmd`를 한 번 실행해 `qwen2.5-coder:1.5b`와 `granite3.3:2b` 두 모델을 확보합니다. Ollama의 모델 다운로드가 성공해야 합니다.
4. GOV RADAR **기존 로컬 Git 저장소 폴더**(폴더에 `.git` 포함)가 있는지 확인합니다. 없다면 콘솔에서 다음 명령으로 **최초 한 번만** 복제할 수 있습니다. 저장소가 크므로 여유 공간이 필요합니다.

   ```powershell
   git clone --depth 1 --branch src https://github.com/leedukyoung74-wq/govradar-site.git
   ```

5. `RUN_SELF_TEST.cmd`에서 모든 패키지 자체 테스트를 통과하는지 확인한 다음 `START_WMM_AUTOCODER.cmd`를 실행합니다. 저장된 경로가 없으면 프로그램이 기존 저장소를 찾거나 선택을 요청합니다.
6. 시작 창은 **열어 두세요**. GitHub 승인 작업이 있으면 최대 4분 주기로 수신하고 대기열을 실행합니다. 첫 안전 검증 Issue는 [#487](https://github.com/leedukyoung74-wq/govradar-site/issues/487)입니다.
7. `CHECK_AUTOCODER_STATUS.cmd`로 워커 상태를 확인하고 `%LOCALAPPDATA%\WMM\LocalAutoCoder\reports\GH-000487.json`의 실제 결과를 확인하세요. 이 경로의 결과가 **없으면 실행 증명이 없습니다**.

`test_mode="static"` 작업은 Python 구문검사·Git diff 검사를 수행합니다. 전체 `unittest` 테스트는 외부 Python 코드를 사용자 PC 권한으로 실행하기 때문에 기본 차단됩니다. 신뢰 가능한 코드에 대해 명시적으로 허용할 경우에만 다음처럼 실행하세요.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\START_WMM_AUTOCODER.ps1 -AllowUnittest
```

Git worktree와 오프라인 unittest는 **운영체제 수준 보안 샌드박스가 아닙니다**. Python 테스트는 시스템 파일·네트워크 권한을 별도로 제한하지 않으므로 중요 파일이 있는 PC에서는 신중하게 허용하세요.

## 4. 일회성 자동 시작(선택)

Windows에 로그인할 때 자동으로 시작하고 싶으면 **기존 네이티브 TURNKEY/구형 자동코더가 실행 중이 아님을 확인한 후에만** `OPTIONAL_ENABLE_AT_LOGIN.cmd`를 사용자 본인이 실행할 수 있습니다. 이는 Windows Task Scheduler에 예약 작업을 새로 만들지 않습니다. 화면에 보이는 `START_WMM_AUTOCODER.cmd` 바로가기 1개를 로그인 Startup 폴더에 등록합니다. 이를 해제하려면 `OPTIONAL_DISABLE_AT_LOGIN.cmd`를 실행합니다.

로그인 자동 시작은 **PC가 꺼져 있을 때는 실행되지 않고, 로그아웃 상태에서 24시간 서버처럼 동작하지도 않습니다**. 기존 스케줄러와의 충돌 확인은 작업 이름 기반의 제한적 진단이며, 기존 TURNKEY 실제 실행 상태와 연결을 보증하지 않습니다.

## 5. 정상 결과 판정

실제 모델로 검증된 자동코딩을 완료했다고 하려면 아래 모두 확인해야 합니다.

- `health.json`이 최신으로 갱신되고 `worker_state=RUNNING`이어야 함(이것만으로 작업 성공은 아님).
- `reports\GH-000487.json`에 `model_backend=ollama_local`, `coder_model_called=true`, `reviewer_model_called=true`, `commit` 40자리 SHA, `changed_files`와 `diff_sha256`가 있어야 함.
- `status=LOCAL_REVIEWED_STATIC_ONLY`이면 **정적 검사만 통과**했음을 뜻합니다. 전체 테스트·사이트 게시 성공으로 해석하지 않습니다.
- `status=HOLD`일 때는 `block_reason`을 확인하고, 실패 원인을 해결하기 전에 임의 재실행하면 안 됩니다.
- GitHub Issue #487 접수 자체는 실행 성공 증거가 아닙니다.

## 6. v0.2 개선 사항

- 테스트 전후 코드 파일 바이트 비교, unstaged 변경 및 실제 커밋 파일 범위 재검증
- GitHub Issue 승인/범위/작성자/열림 상태를 작업 시작과 커밋 직전에 재확인
- Issue 개정 충돌 시 이전 PENDING 작업 강제 HOLD
- GitHub 새 이슈 100건 초과 페이지 및 API 갱신시각 커서 처리(최대 500개/초기 스캔)
- Git 원격 경로 위장 방지와 Git 훅 자동실행 차단
- 명백한 민감키 패턴 차단 및 unittest 프로세스에서 대부분 인증 관련 환경변수 제거
- Python unittest는 명시적으로 로컬 허용하지 않으면 BLOCK
- 로컬 health heartbeat·읽기전용 상태 확인, Windows 로그인 시작 바로가기 선택 옵션
- 편집 파일 수·파일 크기·diff 크기·작업공간 개수 상한, 기존 보고서 증거 유지

## 7. 지금 어디까지 검증됐나

| 확인 항목 | 2026-12-03 판정 |
|---|---|
| Python 로컬 실행기 소스 작성 | 완료 |
| 실제 임시 Git worktree에 모의 모델 수정/검토/커밋 | 오프라인 PASS |
| 127.0.0.1 모의 Ollama HTTP 서버 → 실제 JSON API → Git 커밋 | 테스트 PASS. **실제 모델이 아님** |
| 패키지 자체 회귀테스트 | 68건 통과, 오류 0 |
| GitHub 첫 공식 시험 작업지시 #487 | 등록 확인(실행 증거 아님) |
| Windows 사용자 PC에서 Ollama 두 모델 실제 추론 | **아직 검증 안 됨** |
| 기존 WMM TURNKEY v0.24 네이티브 원장 연결 | **미연결** (원본 계약 확보 전) |
| ChatGPT 대화 내용 자체를 PC가 자동 수신 | **구현 안 됨**. ChatGPT가 구조화 지시를 GitHub Issue로 등록하면 수신 가능 |
| 원격 PR 생성, CI 검증, 운영 배포 | **미구현 / 금지** |

**다음 필수 게이트**: 사용자의 실제 Windows에서 첫 모델 호출 + 로컬 Git 커밋 및 보고서 readback을 확인하고, TURNKEY v0.24 실제 원본/계약 확보 후 기존 단일 큐에 통합. 그 전까지 새 스케줄러/새 native queue를 추가해 병렬 운영하는 것은 금지합니다.


## 빠른 실행(Windows 1회 선택)

`ONE_CLICK_INSTALL_AND_START.cmd`를 더블클릭하면 무료 Ollama 모델을 확보하려 시도하고 로컬 코더를 실행합니다. **수 GB 모델 다운로드 가능**, 기존 Python·Git·Ollama 설치는 필요합니다. 최초에 GOV RADAR의 기존 로컬 Git 저장소 위치를 찾지 못하면 선택창이 열립니다. 다운로드는 무료 모델을 사용자 PC에 받는 것이지 유료 API 호출이 아닙니다. 기존 TURNKEY와 동시 실행하지 말고 Windows를 켜 둬야 동작합니다. 로그인 자동 시작은 별도 선택 기능으로 유지하며 자동 등록하지 않습니다.

## 8. v0.3 — 실코딩 전 단계의 독립 검증·정확한 QA 판정 (추가)

**이전 ZIP 대신 최신 v0.9만 사용하세요.** 기존 구버전과 동시에 실행하지 마세요. v0.2 로컬 상태(`/WMM/LocalAutoCoder`)는 유지됩니다. 이미 v0.1~v0.3 작업이 진행 중이면 정상 종료 후 v0.4로 교체해야 합니다. 기존 작업 결과·실패 원장·Git branch를 임의 삭제하지 않습니다.

- **0건 테스트 차단**: Python 버전에 따라 `unittest`가 0건 실행에서 성공 종료코드 0 또는 오류코드 5를 돌려줄 수 있습니다. v0.3은 실제 `Ran N tests` 수를 확인하고 0건이면 `UNITTEST_ZERO_TESTS`로 HOLD합니다.
- **skip 및 예상 실패 차단**: 최종 unittest 결과가 정확한 `OK`가 아니면 HOLD합니다. `OK (skipped=1)`, `OK (expected failures=1)` 등은 전면 품질 PASS가 아닙니다. 테스트 스크립트가 stdout에 결과를 위조해도 runner의 stderr 결과로 판정합니다.
- **로컬 Git 커밋 교차확인**: `AUDIT_LOCAL_COMMITS.cmd`를 실행하면 `reports/*.json`의 커밋 SHA, 부모 SHA, 실제 변경 파일, Git 상태, diff SHA256를 로컬 Git에서 다시 읽어 대조합니다. 실패·보류 결과는 PASS로 전환되지 않습니다. **모델의 실제 추론/검수 신원을 암호학적으로 증명하는 수단은 아닙니다.**
- **Ollama 2모델 LIVE 진단**: Windows에서 `CHECK_REAL_OLLAMA_MODELS.cmd`를 실행하면 `qwen2.5-coder:1.5b`, `granite3.3:2b`에 각각 구조화 JSON으로 실제 추론을 요청합니다. `local_model_probe.json`을 저장합니다. 이는 파일을 수정하지 않는 연결 시험이며 자동코딩 작업 성공과는 별도입니다.
- **긴 요청 시 상태 표시**: 각 Ollama 응답 최대 180초 × 2 및 테스트 최대 240초 등을 고려해 heartbeat 미갱신 판정 한도를 11분으로 수정했습니다. 실제 성공 여부는 `reports/`와 `AUDIT_LOCAL_COMMITS.cmd`로 확인해야 합니다.
- 새 Windows Scheduler/서비스 등록, 유료 API, GitHub 자동 PR/merge, 운영 배포는 구현하지 않았습니다.

### 실행 순서 권장

`RUN_SELF_TEST.cmd` → `START_WMM_AUTOCODER.cmd` → `CHECK_REAL_OLLAMA_MODELS.cmd` → `CHECK_AUTOCODER_STATUS.cmd` → `AUDIT_LOCAL_COMMITS.cmd`.

첫 GitHub 파일 수정 시험은 **Issue #487**이며, 로컬 `reports/GH-000487.json`에 실제 커밋이 생성되기 전에는 실행 성공이 아닙니다. `doctor` 명령은 모델 이름만 점검하며 `probe`가 실제 모델 추론을 확인합니다. `audit`은 저장된 로컬 커밋을 재검증합니다.

### 중요한 한계

*이 ZIP은 사용자의 Windows PC를 원격 조종하거나 ChatGPT 대화를 직접 백그라운드 수신하지 못합니다.* 사용자가 PC에서 실행해야 하며, GitHub 승인 Issue 또는 로컬 inbox의 명시적 작업만 수신합니다. 코드가 `LOCAL_REVIEWED_TESTED`여도 운영 환경 통합 CI/배포는 별도 승인·검증 관문입니다. Ollama 모델은 같은 PC에서 실행되므로 별도 모델 사용만으로 보안상 독립 감사를 보장하지 않습니다.


## 9. v0.4 실제 변경 사항 — 중단 복구 · 로컬 프라이버시 · Windows 경로 검사

**68/68 오프라인 테스트 통과(모의 Ollama 응답을 사용하며 사용자 Windows 실제 모델 검증은 아님).** 기존 v0.3과 동일한 로컬 상태 경로를 사용하므로 이전 버전의 실행을 완전히 종료한 다음 v0.4를 사용해야 합니다.

- **검증된 중단 복구만 허용**: PC가 꺼지거나 Python 프로세스가 강제 종료되어 `RUNNING`이 남으면 먼저 `HOLD_INTERRUPTED`로 격리합니다. 그 직전 이미 완료보고와 로컬 Git 커밋이 *모두* 존재하고, 독립 Git 감사에서 실제 파일 범위·부모 커밋·diff SHA를 확인했으며, `model_backend=ollama_local` 등 보고 조건이 맞는 경우에만 데이터베이스의 완료 상태를 되살립니다. 이 과정에서 AI 코더를 재호출하지 않습니다. 그 외에는 절대로 임의 재시도하지 않습니다. **보고 파일은 독립적으로 서명된 증명서가 아니며, 악성 로컬 관리자에 대한 방어는 아닙니다.**
- **GitHub 승인 취소 반영**: 중단 복구하려는 작업이 GitHub Issue 기반이면 지금도 해당 Issue가 열려 있고, 승인과 작업 범위가 변하지 않았는지 온라인으로 다시 검증해야 합니다. GitHub 연결 실패나 승인 취소 시 자동 복구하지 않습니다.
- **로컬 모델 데이터 외부 유출 방지**: Ollama API는 `http://127.0.0.1:<포트>`만 허용하고 HTTP(S) 프록시 환경변수를 상속하지 않습니다. 리다이렉트/비로컬 URL/과도한 응답을 거부합니다. 코딩 모델에 전달되는 기존 소스와 사용자 지시가 사내 프록시 등으로 전달되는 사고를 줄이기 위한 조치입니다.
- **Windows 충돌 경로 차단**: `CON.py`, `NUL.js`, `LPT1.py`, 대소문자만 다른 파일, 끝에 점이 붙은 디렉터리 이름 등 Windows 파일시스템의 충돌·장치 경로를 거부합니다.
- **진단 정확성**: `health.json`에 GitHub 원격 수신 오류가 나면 `remote_poll_status=HOLD`와 오류 원인을 분리 기록합니다. 로컬 워커가 살아 있다는 사실과 GitHub 작업 접수가 정상이라는 사실은 다릅니다.
- **패키지 무결성 확인**: `VERIFY_PACKAGE_INTEGRITY.cmd`를 실행하면 `MANIFEST_SHA256.json`에 기록된 파일별 해시·바이트 길이와 실제 압축 해제된 내용을 대조합니다. `ONE_CLICK_INSTALL_AND_START.cmd`도 실행 전 이 검사를 수행합니다. **자체 manifest는 서명이 아니므로 작성자 신원이나 외부 공격자의 ZIP 변조를 보증하지 않습니다.** 최초 다운로드는 신뢰 가능한 원본이어야 합니다.
- **추론 검토 이유 강제**: 리뷰 모델이 `approved=true`만 내고 검토 이유를 비워두면 HOLD합니다. AI가 NUL 바이트를 포함한 소스를 제안하면 쓰기를 거절합니다.

### 추가한 검사 시나리오

가짜/Ollama 모의 HTTP 서버를 통한 요청에서 프록시 누출 방지, 외부 도메인으로의 리다이렉트 차단, 모델 응답 크기 상한, 중복 작업의 비재실행, 잘못된 Git diff 보고서 차단, 승인 취소 시 재개 차단, 중단 작업 보고서 미존재 시 HOLD, Win32 예약 경로 및 대소문자 충돌 차단, manifest 파일 변조·중복·누락 탐지가 포함됩니다.

### 정확한 상태

`V04_OFFLINE_TESTS_68_PASS / ZIP_CONTENTS_VERIFIED / WINDOWS_REAL_OLLAMA_UNTESTED / FIRST_GITHUB_TASK_NOT_EXECUTED_ON_PC / NATIVE_TURNKEY_UNCONNECTED / NO_REMOTE_PUSH_OR_PRODUCTION_DEPLOY`

**운영 한계**: 이 독립 실행기는 네이티브 TURNKEY v0.24와 통합된 중앙 단일 큐가 아니며, 사용자 PC가 꺼지면 돌아가지 않습니다. 외부 네트워크가 막히면 GitHub 신규 지시를 수신할 수 없습니다. 모델 2개 사용은 독립 전문가 보안감사와 동의어가 아닙니다. GitHub Issue의 작업 내용은 공개 저장소에 기록되므로 계정/계약/고객의 비공개 자료를 입력하지 마세요.


## 10. v0.5 — 로컬 작업 취소, 재시작 안전, 검수 실행 파일 보호

기존 TURNKEY 원본과 통합된 것이 아닌 **독립 로컬 워커**에서 명시적으로 취소할 수 있게 했습니다. Windows 사용자가 v0.5에서 실행할 수 있는 `CANCEL_AUTOCODER_TASK.cmd`를 추가했습니다.

- 실행하면 작업 ID를 요청합니다. 예: `GH-000487`. 기존 설치 시 저장된 `pc-config.json`에서 Git 저장소 경로를 읽습니다. 사용자가 승인하지 않은 예약작업이나 원격 Git 작업은 변경하지 않습니다.
- **대기 중인 작업**: SQLite 상태를 `HOLD_CANCELLED`로 변경하고 작업 ID별 취소 마커(`%LOCALAPPDATA%\WMM\LocalAutoCoder\cancellations\<id>.json`)를 기록합니다. 이후 자동 코딩되지 않습니다.
- **실행 중인 작업**: 완료까지 처리 중인 Ollama HTTP 요청을 즉시 강제 종료하지는 않습니다. AI 응답 이후, 검토 후, 커밋 전 및 커밋 직후에 마커를 재확인합니다. 취소 도착이 늦어 이미 로컬 커밋이 생성되었더라도 사용자 승인 없이 병합·배포하지 않고 `HOLD_CANCELLED`와 감사용 로컬 커밋 증빙을 유지합니다.
- **PC 재부팅**: 취소 마커는 파일로 보존되고 이전 RUNNING 작업은 격리합니다. 취소가 기록된 작업을 검증된 성공으로 자동 복구하지 않습니다.
- **이미 완료된 로컬 커밋**: 취소 명령은 성공을 허위로 되돌리지 않습니다. `ALREADY_COMMITTED_MANUAL_REVIEW_REQUIRED`로 보고합니다. 이 경우 로컬 커밋의 승인·폐기 판단이 필요하며, 자동으로 코드를 삭제하거나 원격 서버를 수정하지 않습니다.
- **무결성 강화**: 패키지의 SHA-256 검사는 목록에 적힌 파일과 함께, 목록에 없는 스크립트·테스트 파일이 끼워 넣어졌는지도 확인합니다. 단, 체크섬이 서명/작성자 인증을 제공하지 않는다는 한계는 동일합니다.

### 취소 실행 예시

더블클릭: `CANCEL_AUTOCODER_TASK.cmd` → 작업 ID 입력. 또는 수동 PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\CANCEL_WMM_TASK.ps1 -TaskId 'GH-000487'
```

**주의:** 이 명령을 실행하지 않으면 자동 취소되지 않습니다. GitHub Issue를 닫거나 승인 내용을 바꾼 경우에도 이미 시작된 작업에 대한 원격 검증은 코드 작성 직전/커밋 직전 단계에서 수행되며, 인터넷 연결이 없으면 HOLD합니다. 취소 파일과 로컬 데이터베이스는 사용자 PC에 저장됩니다. 사용자 PC 외부의 ChatGPT가 이를 직접 접근하거나 강제 종료하는 기능은 없습니다.

**실제 Windows Ollama 코딩은 여전히 별도 실기기 확인 필요**: `CHECK_REAL_OLLAMA_MODELS.cmd` → `START_WMM_AUTOCODER.cmd` → `CHECK_AUTOCODER_STATUS.cmd` → `AUDIT_LOCAL_COMMITS.cmd` 순서로 검증하세요. 검수용 GitHub #487 작업이 생성되어 있다는 사실만으로 실행 완료로 판단하지 않습니다.


## 11. 첫 실PC 자동코딩 검증 — 다른 업무를 실행하지 않음

`RUN_FIRST_REAL_AUTOCODE_TEST.cmd`를 추가했습니다. 이전 코드의 `once` 명령은 대기열 첫 작업을 가져왔으나, **v0.5는 `--task-id GH-000487`**을 제공해 오직 GitHub #487만 골라 수행합니다. 다른 업무가 앞에 있어도 가져오지 않습니다.

실행 순서(실제 사용자 PC에서만):

1. 패키지 SHA-256 무결성 확인.
2. 기존 TURNKEY/구형 작업 스케줄러 중복 가동 여부 검사.
3. Ollama 두 모델 존재 검사.
4. `qwen2.5-coder:1.5b`와 `granite3.3:2b`에 각각 **실제 추론** 요청(`probe`). 모의 응답이 아닙니다.
5. GitHub 공개 Issue #487의 실제 열림/계정/JSON 승인 상태를 검사해 **그 작업 한 건만** `once` 실행.
6. 생성된 `GH-000487.json` 보고서와 Git worktree의 파일 범위·diff SHA256·커밋 부모를 `audit`로 확인.

단계 중 하나라도 실패하거나 일치하지 않으면 `PILOT DID NOT PASS`를 표시합니다. 성공 시에도 로컬 브랜치에만 커밋이 있고 원격 GitHub에 코드가 push/merge되지 않으며 운영 웹사이트에 자동 반영되지 않습니다.

**기존 #487을 이미 처리했다면** 재코딩을 하지 않고 `audit` 단계에서 실제 과거 커밋을 검증할 수 있습니다. 성공 보고서를 찾지 못하면 `audit`가 실패합니다. 이 결과가 실제 PC에서 확인되기 전까지 `LIVE_OLLAMA_E2E_PENDING`을 유지합니다.

1회 시험이 성공한 후에만 별도 `START_WMM_AUTOCODER.cmd`로 장기 실행을 시작하세요. 기존 TURNKEY v0.24 중앙 큐 통합은 여전히 미완료이며, 두 실행기를 동시에 켜지 마세요.


## 12. v0.7 — 첫 검증 작업의 '단독 실행' 실질 보장

이전 v0.5는 `once --task-id GH-000487`로 실행 대상을 제한해도, 실행 직전에 전체 공개 GitHub Issue(최대 500건)와 로컬 inbox를 모두 접수하고 다른 중단 작업의 복구 상태를 갱신했습니다. 이것은 첫 검증을 **오직 한 작업만 대상으로 한다**는 운영 요구와 맞지 않았습니다.

v0.7 수정 내용:

- 특정 `--task-id GH-000487`가 지정되면 GitHub `/issues/487` 한 건에만 **읽기 전용 GET**을 호출합니다. 다른 이슈 목록 조회, 로컬 inbox 파일 접수, 다른 `RUNNING` 작업의 HOLD 전환, 다른 중단 작업 복구는 이 경로에서 수행하지 않습니다.
- 불일치하는 GitHub 번호/주소, 폐쇄, 작성자 위조, pull_request, 승인 철회, JSON 포맷 변조를 거절합니다. 현재 Issue의 권한과 내용은 AI 코딩 전·로컬 커밋 직전에 **각각 재확인**합니다.
- 같은 작업 ID로 개정된 GitHub 승인 내용을 받으면 기존 PENDING 작업을 `HOLD_CONFLICTING_REVISION`으로 격리하고 자동으로 새 코드를 실행하지 않습니다.
- 지정한 작업이 없거나 이미 완료/보류 상태여서 새 작업을 실행하지 않았는데도 exit 0으로 성공 표시하던 경로를 바꾸었습니다. `--task-id`에서 `NO_PENDING_WORK`이면 exit 2가 됩니다. 기존 완료된 커밋은 `AUDIT_LOCAL_COMMITS.cmd`로 재검증하세요.
- 신규 `tests/test_wmm_v06_targeted.py`는 단독 GitHub GET, 다른 작업 보호, 취소·개정 차단, 임시 Git 저장소의 실제 로컬 커밋까지 모의 모델로 검증합니다.

**실행 방법은 동일:** 오직 사용자 Windows PC에서 `RUN_FIRST_REAL_AUTOCODE_TEST.cmd`를 선택 실행하십시오. 실제 모델 두 개의 결과와 `%LOCALAPPDATA%\WMM\LocalAutoCoder\reports\GH-000487.json` 및 Git 커밋이 확인되지 않으면 실기기 PASS가 아닙니다.

**제약:** 현재 ZIP 코드는 네이티브 TURNKEY v0.24 중앙 큐에 연결된 것이 아닙니다. 기존 엔진이 실제 실행 중일 경우 중복으로 실행하지 마세요. GitHub Issue 본문은 공개 자료로만 작성하고 비밀키·고객정보를 넣지 마세요. Windows PC가 꺼지거나 모델 추론이 실패하면 자동 개발이 진행되지 않습니다.


## 12. v0.7 — GitHub 정기 수신의 원본 검증 일원화 (2026-12-03)

- 지정된 `#487` 한 건 실행뿐 아니라, 4분 간격으로 **여러 GitHub Issue를 수집하는 경로도 같은 엄격한 검증 함수**를 사용합니다. 즉 Open 상태, canonical `github.com/<owner>/<repo>/issues/<number>` 주소, 정확한 번호, 저장소 소유자 작성, PR이 아닌 이슈, 구조화된 JSON 승인 모두 확인됩니다.
- `fetch_github_json`은 **`https://api.github.com/repos/.../issues`** 이외의 URL을 거부합니다. 리다이렉트, 사용자 PC 프록시 경유를 차단하며, 3MB가 넘는 응답은 거절합니다. GitHub 연결 실패 시 `HOLD`이며 정상 수신으로 보고하지 않습니다.
- **104개 오프라인 테스트 통과**, 0 skip. 임시 Git 저장소와 synthetic localhost Ollama 응답을 이용한 검사입니다. **Windows 사용자 PC의 실제 Ollama 두 모델 자동코딩은 아직 검증되지 않았습니다.**
- 새로운 원격 GitHub push, PR, deploy, 스케줄러, 유료 모델 API는 생성·실행하지 않았습니다.
- 기존 v0.6을 실행 중이면 먼저 종료한 다음 v0.7을 사용하세요. 기존 작업 DB나 reports는 자동 삭제하지 않습니다.
- 첫 실행에서는 `RUN_FIRST_REAL_AUTOCODE_TEST.cmd`로 `GH-000487` 하나를 시험하고, 정상 보고서·로컬 Git 커밋을 감사한 뒤에만 전체 워커를 시작하세요. 이것은 실제 PC에서 사용자가 실행해야 합니다.


## v0.13 저장소 혼동 방지

새 SQLite 대기열은 Git 원본 저장소의 위치·공통 Git 디렉터리·원격 주소 지문에 고정됩니다. 기존 기록을 새 저장소에 자동 연결하지 않습니다. `REPOSITORY_BOUND_QUEUE_KO.md`에 신규 설치·이전 대기열 `HOLD_LEGACY_REVIEW` 및 **사용자 승인형** `REVIEW_AND_BIND_LEGACY_QUEUE.cmd` 절차가 있습니다. 재부팅/Windows 실제 모델 검증은 아직 진행되지 않았습니다.


## v0.14: 실행 중 저장소 연결 재검사 · 제한적 비정상 종료 재기동

작업 접수·커밋 직전 원본 Git 저장소 연결을 재확인합니다. 별도 사용자가 직접 실행하는 `START_SUPERVISED_AUTOCODER.cmd`는 예상치 못한 종료에 한하여 최다 두 번 재시작하며, 오류 종료 코드 2 또는 안전 게이트 위반은 재시작하지 않습니다. 상세한 검증 범위·복구 상태·실기기 제한은 `SUPERVISED_RECOVERY_KO.md`를 참조하십시오. 운영 사이트 배포·자동 병합·유료 API는 허용하지 않습니다.

## v0.14.1: 감독자 안전 종료 개선

- `START_WMM_AUTOCODER.ps1`의 설치/저장소/승인/검수 예외를 안전 차단 종료코드 2로 전달하여 감독자가 같은 잘못된 작업을 반복하지 않습니다.
- 워커가 처리하지 못한 예기치 않은 종료코드 1만 기존 재기동 상한의 후보로 처리합니다.
- Windows Ctrl+C 중단 시 `taskkill /PID /T /F`로 감독자가 시작한 PowerShell 및 하위 Python 프로세스 트리를 종료 요청합니다. 확인 실패 시 `HOLD_CHILD_SHUTDOWN_UNCERTAIN`으로 남깁니다.
- Linux 및 Windows 모의 테스트만으로 사용자 PC에서 모든 하위 프로세스가 사라짐을 보증하지 않습니다. Windows Job Objects 등 더 강한 프로세스 격리/감시는 향후 실기기 검증이 필요합니다.

**이 패키지는 운영 배포가 아닌 검토용입니다.** 사용자 PC의 Ollama 첫 시험 및 TURNKEY 중앙 큐 통합은 아직 검증되지 않았습니다.

## v0.14.2: 재부팅 이후 불확실한 감독자 세션 격리

이전 실행이 `WORKER_CHILD_ACTIVE`, `UNEXPECTED_EXIT_RESTART_PENDING`, 반복 재시작 예산 소진 또는 미확인 종료 오류로 끝났다면 자동 재로그온이 **같은 작업을 다시 실행하지 못하게 차단**합니다. 작업자가 종료됐는지 현장에서 확인한 후, 명시적 절차 `ACKNOWLEDGE_PREVIOUS_SUPERVISOR_HOLD.cmd`로 보류 상태를 확인할 수 있습니다. 확인 과정은 이전 `RUNNING` 작업을 `HOLD_INTERRUPTED`로 격리할 뿐 다시 코딩하지 않습니다. 자세한 절차는 `SUPERVISED_RECOVERY_KO.md`를 참조하십시오.

## v0.14.3 첫 GitHub 조회 시간 기준 보정

단조시계(monotonic)의 기준점은 보장되지 않습니다. 이전에는 다음 조회 시점을 숫자 `0.0`으로 시작해 시계 값이 음수인 환경에서 GitHub 승인 작업의 **첫 조회가 건너뛰어질 수 있었습니다**. 이제 첫 조회 여부를 `None`으로 구분해 첫 조회는 즉시 수행하고, 성공·실패 이후부터 4분 이상 재조회 제한을 적용합니다. 이는 빈도 제한 회피나 무한 재조회가 아닌 첫 조회 누락 방지입니다.
