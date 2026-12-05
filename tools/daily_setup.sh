#!/bin/bash
# 예약 작업 시작용: 새 세션에서 작업 폴더를 복원한다. 사용: daily_setup.sh <master.key 내용>
set -e
# 2026-11-29 대표 지시: 공개 연락처·커밋 작성자 이메일을 Gmail 로 통일(예약 작업 설정에 남은 옛 주소를 여기서 덮어쓴다)
git config --global user.email "leedukyoung74""@""gmail.com"
G=https://github.com/leedukyoung74-wq/govradar-site
cd /home/claude
[ -d site/.git ] || git clone -q -b src $G site
[ -d govradar-live/.git ] || git clone -q --depth 1 -b live $G govradar-live
[ -d site/data_branch/.git ] || git clone -q --depth 1 -b data $G site/data_branch
mkdir -p site/private && printf '%s' "$1" > site/private/master.key
cd site && python3 tools/vault.py unpack && ls export/countries | wc -l
# 검사 통과한 나라 조사(암호화 저장분)를 반영 — 실패해도 게시는 계속 (2026-11-29)
mkdir -p private; : > private/setup_status.txt
rm -rf private/lastgood && mkdir -p private/lastgood && cp -a export private/lastgood/export && { [ -d src/i18n_data ] && cp -a src/i18n_data private/lastgood/i18n_data || true; }   # 부분 쓰기 대비 직전 정상본
# 2026-12-05 v2 (지시서 20): 행 단위 반영 — 정상 반영된 나라는 유지, 막힌 행만 보고. 도구가 중간에 죽었을 때만 직전 정상본 복원.
ov=0; python3 tools/country_overlay.py apply > private/overlay.log 2>&1 || ov=$?   # set -e 아래에서도 종료코드만 받음
grep '^country_overlay:' private/overlay.log || true
if grep -q '^country_overlay: APPLIED_LOCAL' private/overlay.log || grep -q '^country_overlay: no queue' private/overlay.log; then
  [ "$ov" = 0 ] && echo "country_overlay=ok" >> private/setup_status.txt || echo "country_overlay=PARTIAL ($(grep -c 'BLOCKED' private/overlay.log) blocked lines; applied rows kept)" >> private/setup_status.txt
else
  rm -rf export && cp -a private/lastgood/export export; { [ -d private/lastgood/i18n_data ] && rm -rf src/i18n_data && cp -a private/lastgood/i18n_data src/i18n_data || true; }
  echo "country_overlay=CRASHED (restored last-good export)" >> private/setup_status.txt; echo "country overlay CRASHED — last-good restored"
fi
# 대비·전망 자료(ChatGPT 수집 → 무료 검사 통과분, data 브랜치 hz/foresight.json)를 게시 전에 합친다. 실패해도 게시는 계속.
if python3 tools/foresight_merge.py .; then echo "foresight=ok" >> private/setup_status.txt; else echo "foresight=FAILED (last-good kept)" >> private/setup_status.txt; echo "foresight merge FAILED — last-good kept"; fi
