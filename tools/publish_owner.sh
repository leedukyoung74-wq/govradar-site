#!/bin/bash
# P0 보안(2026-12-05): 회원·금고 자료(m/)의 공개 data 브랜치 게시 중단 — 비공개 저장소 전환 전까지.
if [ "${WMM_ALLOW_PUBLIC_VAULT_WRITE:-0}" != "1" ]; then echo "STOP: public member/vault publish disabled (P0 security)"; exit 1; fi
# 회원 전용 자료 암호화 + 운영자 전체 화면 + 작업용 금고(vault)를 GitHub data 브랜치에 올림 (Netlify 크레딧 0)
set -e
cd /home/claude/site
python3 tools/member.py encrypt >/dev/null
python3 tools/owner.py >/dev/null
python3 tools/vault.py pack >/dev/null
cd data_branch && git fetch -q origin data && git rebase -q --autostash origin/data 2>/dev/null || true
git add m feeds
if git diff --cached --quiet; then echo "data 변경 없음"; exit 0; fi
git -c user.name="GOV RADAR bot" -c user.email="leedukyoung74@gmail.com" commit -qm "Member data, owner snapshot, vault $(date +%F)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01NTgYhkF5aJdTG9EAqpbL7Z"
git push -q origin data && echo "data 브랜치 게시 완료"
