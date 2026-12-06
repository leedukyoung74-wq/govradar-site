#!/bin/bash
# 게시 직전 비밀값 누출 검사 v2 (2026-12-05, ChatGPT 14-(1)·18): live 커밋·푸시 '전' 후보 전체 + staged diff 검사. fail closed.
# - 키는 환경변수 WMM_LEAK_KEY 로만 받음(소스·로그에 넣지 않음). CI 에서 키 없으면 STOP.
# - grep 종료코드 구분: 0=발견 STOP, 1=없음, 그 외(읽기 오류 등)=STOP. find 오류도 STOP.
# - 대상이 없거나, 대상/내부에 심볼릭 링크가 있으면 STOP(링크는 grep -r 이 따라가지 않아 검사 누락 위험).
# 사용: tools/leak_check.sh <dir>...   (현재 폴더가 git 저장소면 staged diff 도 검사)
set -Eeuo pipefail
stop() { echo "STOP: $*"; exit 1; }
if [ -z "${WMM_LEAK_KEY:-}" ]; then
  [ "${CI:-}" = "true" ] && stop "leak check key not provided in CI"
  echo "leak_check: skipped (local run without key)"; exit 0
fi
[ "$#" -gt 0 ] || stop "no leak check target"
K="$WMM_LEAK_KEY"; K="${K%%[[:space:]]}"; [ -n "$K" ] || stop "leak check key empty"
for d in "$@"; do [ -e "$d" ] || stop "leak check target missing: $d"; [ ! -L "$d" ] || stop "leak check target is a symlink: $d"; done
L=$(find "$@" -type l -print) || stop "find failed (symlink scan)"
[ -z "$L" ] || stop "symlink inside publish candidate"
P=$(find "$@" \( -name 'master.key' -o -name '.vault_sha' -o -path '*/private/*' \) -print) || stop "find failed (private scan)"
[ -z "$P" ] || stop "private file in publish candidate"
rc=0; grep -rlqF -e "$K" -- "$@" || rc=$?
case $rc in 0) stop "secret value found in publish candidate";; 1) ;; *) stop "read error during secret scan (grep exit $rc)";; esac
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  T=$(mktemp); trap 'rm -f "$T"' EXIT
  git diff --cached --binary > "$T" || stop "could not read staged diff"
  rc=0; grep -qF -e "$K" -- "$T" || rc=$?
  case $rc in 0) stop "secret value found in staged diff";; 1) ;; *) stop "read error during staged diff scan (grep exit $rc)";; esac
fi
echo "leak_check: ok"
