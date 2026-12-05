#!/bin/bash
# 금고 최신성 확인 (2026-12-05 v2, ChatGPT 14-(2)): 파일 없음·원격 조회 실패·해시 계산 실패·불일치 = 모두 STOP(fail closed).
# 사용: tools/vault_guard.sh <site_root>   (data_branch/ 와 private/.vault_sha 가 있어야 함)
set -Eeuo pipefail
cd "${1:-.}"
[ -d data_branch/.git ] || { echo "STOP: data_branch checkout missing"; exit 1; }
[ -f data_branch/m/vault.json ] || { echo "STOP: data_branch/m/vault.json missing"; exit 1; }
git -C data_branch fetch -q origin data || { echo "STOP: could not fetch data branch to verify the saved vault."; exit 1; }
git -C data_branch cat-file -e origin/data:m/vault.json || { echo "STOP: origin/data:m/vault.json unreadable"; exit 1; }
R=$(git -C data_branch show origin/data:m/vault.json | sha256sum | cut -d' ' -f1)   # 파일 바이트 그대로(기존 .vault_sha 와 같은 방식)
[[ "$R" =~ ^[0-9a-f]{64}$ ]] || { echo "STOP: vault hash failed"; exit 1; }
L=$(cat private/.vault_sha 2>/dev/null || true)
[ "$R" = "$L" ] || { echo "STOP: newer saved data exists (data branch m/vault.json). Run: git -C data_branch pull -q origin data && python3 tools/vault.py unpack, then rebuild."; exit 1; }
echo "vault_guard: ok"
