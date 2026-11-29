#!/bin/bash
# 사용: batch_go.sh d1 "메시지"  → 검사 통과한 나라 자료를 암호화해 data 브랜치에 저장(2026-11-29 개편).
# 반영(빌드·게시)은 다음 자동 게시(13:37·18:37)의 daily_setup.sh 가 tools/country_overlay.py apply 로 한다.
# 예전처럼 이 단계에서 빌드·게시·금고 재암호화(publish_owner)를 하지 않는다 — 예약 작업에서 금고 재작성이 막혀 반영이 멈추던 문제 해결.
set -e
S=${SCRATCH:-/tmp/run}
cd /home/claude/site
python3 tools/country_overlay.py save "$S/$1.json" "$S/${1}_tr.json"
echo "${2:-국가 조사 추가} — 저장 완료, 다음 자동 게시 때 사이트 반영"
