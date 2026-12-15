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
# A failed or incomplete backup must stop before country_overlay can change files.
# Keep a private, unique snapshot until both export and translations are restored.
mkdir -p private
: > private/setup_status.txt
if [ ! -d export ] || [ -L export ] || [ -L src/i18n_data ] || { [ -e src/i18n_data ] && [ ! -d src/i18n_data ]; }; then
  echo 'country_overlay=BLOCKED_UNSAFE_BASELINE' >> private/setup_status.txt
  exit 1
fi
backup=$(mktemp -d private/overlay-backup.XXXXXX)
if ! cp -a export "$backup/export"; then
  echo 'country_overlay=BLOCKED_EXPORT_BACKUP' >> private/setup_status.txt
  exit 1
fi
if [ -d src/i18n_data ]; then
  if ! cp -a src/i18n_data "$backup/i18n_data"; then
    echo 'country_overlay=BLOCKED_TRANSLATION_BACKUP' >> private/setup_status.txt
    exit 1
  fi
else
  : > "$backup/i18n_absent"
fi
if python3 tools/country_overlay.py apply; then
  echo 'country_overlay=ok' >> private/setup_status.txt
  rm -rf -- "$backup"
else
  # Restore the exact pre-overlay directory presence, including absent translations.
  # Never continue to publish after a failed overlay or failed restoration.
  if ! rm -rf -- export src/i18n_data || ! cp -a "$backup/export" export; then
    echo 'country_overlay=BLOCKED_EXPORT_RESTORE' >> private/setup_status.txt
    exit 1
  fi
  if [ ! -f "$backup/i18n_absent" ]; then
    if ! mkdir -p src || ! cp -a "$backup/i18n_data" src/i18n_data; then
      echo 'country_overlay=BLOCKED_TRANSLATION_RESTORE' >> private/setup_status.txt
      exit 1
    fi
  fi
  echo 'country_overlay=FAILED_RESTORED_STOP_PUBLISH' >> private/setup_status.txt
  echo 'country overlay FAILED — pre-overlay snapshot restored; publication stopped'
  exit 1
fi
# 대비·전망 자료(ChatGPT 수집 → 무료 검사 통과분, data 브랜치 hz/foresight.json)를 게시 전에 합친다. 실패해도 게시는 계속.
if python3 tools/foresight_merge.py .; then echo "foresight=ok" >> private/setup_status.txt; else echo "foresight=FAILED (last-good kept)" >> private/setup_status.txt; echo "foresight merge FAILED — last-good kept"; fi
