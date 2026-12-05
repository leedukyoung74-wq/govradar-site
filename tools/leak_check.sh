#!/bin/bash
# 게시 직전 비밀값 누출 검사 (2026-12-05, ChatGPT 14-(1)): live 커밋·푸시 '전'에 후보 파일 전체를 고정문자열로 검사, 하나라도 걸리면 STOP.
# 비밀값은 환경변수 WMM_LEAK_KEY 로만 받는다(스크립트 소스·로그에 넣지 않음). CI 에서 값이 없으면 STOP(검사 생략 금지).
# 사용: tools/leak_check.sh <dir>...
set -Eeuo pipefail
if [ -z "${WMM_LEAK_KEY:-}" ]; then
  if [ "${CI:-}" = "true" ]; then echo "STOP: leak check key not provided in CI"; exit 1; fi
  echo "leak_check: skipped (local run without key)"; exit 0
fi
for d in "$@"; do [ -e "$d" ] || { echo "STOP: leak check target missing: $d"; exit 1; }; done
if grep -rlqF -- "$WMM_LEAK_KEY" "$@" 2>/dev/null; then echo "STOP: secret value found in publish candidate"; exit 1; fi
if find "$@" \( -name 'master.key' -o -name '.vault_sha' -o -path '*/private/*' \) -print -quit | grep -q .; then echo "STOP: private file in publish candidate"; exit 1; fi
echo "leak_check: ok"
