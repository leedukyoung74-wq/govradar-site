#!/bin/bash
# 사이트 업데이트를 Cloudflare(live 브랜치)에만 올림 — Netlify 크레딧 0
set -Eeo pipefail   # 2026-12-05: 파이프 실패도 중단(ChatGPT 14-(2))
cd /home/claude/site
# Guard (2026-11-17): never publish with country data older than the newest saved vault — a manual publish
# from a stale working folder rolled back the daily country refresh once. Fix: python3 tools/vault.py unpack
rm -f private/live_pushed.txt   # 이전 실행 흔적으로 푸시 오판 방지
bash tools/vault_guard.sh . || exit 1   # 파일 없음·조회 실패·불일치 모두 STOP (tools/vault_guard.sh)
# Opt-in P0 release gate (disabled by default until export dates/coverage are approved).
# Set WMM_EXPORT_PREFLIGHT=required only after confirming actual collector schema and policy.
# This must run before any live-branch git operations or rendered-site writes.
case "${WMM_EXPORT_PREFLIGHT:-off}" in
  off)
    echo "INFO: export freshness preflight is OFF; live publication is NOT protected by this optional gate."
    ;;
  required)
    echo "INFO: validating local exported countries before publish"
    python3 tools/check_research_coverage.py --export-dir export/countries --metadata src/countries_meta.json --min-researched "${WMM_EXPORT_MIN_RESEARCHED:-1}" || { echo "STOP: no valid researched country coverage; nothing published."; exit 1; }
    python3 tools/check_export_inputs.py \
      --export-dir export/countries \
      --min-countries "${WMM_EXPORT_MIN_COUNTRIES:-20}" \
      --max-age-days "${WMM_EXPORT_MAX_AGE_DAYS:-7}" || {
        echo "STOP: country export freshness preflight failed; nothing published."
        exit 1
      }
    ;;
  *)
    echo "STOP: WMM_EXPORT_PREFLIGHT must be 'off' or 'required'."
    exit 1
    ;;
esac
python3 tools/signals_i18n.py || exit 1
python3 tools/orgs.py || exit 1   # one 'three entities' block for welcome + main
python3 tools/welcome_i18n/build.py || exit 1
python3 tools/alerts_build.py || exit 1
python3 tools/cyber_build.py || exit 1
python3 tools/i18n_build.py || exit 1
python3 tools/hz_i18n.py || exit 1
python3 tools/text_wrap.py || exit 1   # Korean line breaking on every page (after the page generators)
python3 tools/cf_variant.py dist cf/public
# python3 tools/path4.py cf/public   # WMM 길 네 단계 띠 — 2026-11-28 대표 요청으로 GOV RADAR 메인에서 제거
python3 tools/map_page.py cf/public || exit 1   # 지도 첫 화면 /map/ (2026-11-22 대표 승인)
python3 tools/home_clean.py cf/public || exit 1   # 메인 정리: 솔루션 고르기 + 더 보기 (2026-11-22)
python3 tools/live_page.py cf/public || exit 1   # 실시간 세계 상황판 /live/ (2026-11-22)
python3 tools/todo_list.py cf/public || { cp -f /home/claude/govradar-live/public/data/todo.json cf/public/data/todo.json 2>/dev/null && echo "todo_list=FAILED (previous live todo.json kept)" >> private/setup_status.txt || { echo "STOP: todo_list failed and no previous copy"; exit 1; }; }   # 오늘 조사할 나라 목록 /data/todo.json (ChatGPT·Claude 공용, 무료)
python3 tools/start_page.py cf/public || exit 1   # 체험 첫 화면 /start/ — 맞춤 기회 3건 → 가입 → 회원 (2026-11-29)
python3 tools/buyers_page.py || exit 1   # 공공조달 발주기관 검색(/buyers/, PR #111)
python3 tools/lang_guard.py cf/public
python3 tools/ko_leak_fix.py cf/public || { echo "ko_leak_fix=FAILED" >> private/setup_status.txt; echo "ko_leak_fix FAILED"; }   # 외국어 화면에 남은 한국어 조각 → 영어 (2026-11-29 오픈 전 검수)
python3 tools/site_polish.py cf/public || exit 1   # 탭 아이콘·그림 국기 (2026-11-22)
python3 tools/asset_version.py cf/public
python3 tools/contact_guard.py cf/public || exit 1   # 옛 공개 연락처가 다시 들어와도 Gmail 로 바꿈 (2026-11-29)
python3 tools/cf_beacon.py cf/public || exit 1   # Cloudflare Web Analytics — 모든 HTML 에 정확히 한 번 (2026-12-01)
python3 tools/one_language.py cf/public || exit 1   # 고른 언어로 모든 쪽이 나오게 (live #562·#563, 대표 승인 2026-12-25). 완성된 쪽에 마지막으로 적용
# 게시본(live)에 직접 한 수정이 전체 게시로 지워지지 않게 (2026-12-26). 마지막 전체 게시본·지금 게시본·새로 만든 판을 비교해, 원본에 없는 수정은 게시본 것을 지킨다.
LIVE_SEEN=$(bash tools/live_versions.sh /home/claude/live_versions) || { echo "STOP: 게시본 비교 준비 실패 — live 변경 없음"; exit 1; }
# 언어 기능은 12-25 에 게시본에만 직접 넣었다. 그 전 게시본이면 "그대로"와 "언어 기능을 더한 것" 두 가지와 견준다
cp -a /home/claude/live_versions/base /home/claude/live_versions/base_lang
[ -f /home/claude/live_versions/base_lang/public/assets/wmm-lang.js ] || python3 tools/one_language.py /home/claude/live_versions/base_lang/public || exit 1
python3 tools/keep_live_edits.py --base /home/claude/live_versions/base --base /home/claude/live_versions/base_lang --live /home/claude/live_versions/live --new cf || { echo "STOP: 게시본 수정 보호 실패 — live 변경 없음"; exit 1; }
# P0 SEO gate (#72): 생성된 사이트맵에서 noindex·비정규 주소 제거 후 검증 (live 푸시 전)
python3 tools/repair_sitemap.py cf/public --min-urls 1000 --max-removed 150 --write || { echo 'STOP: unsafe sitemap reconciliation. No live push.'; exit 1; }
python3 tools/finalize_sitemap.py cf/public --min-urls 1000 || { echo 'STOP: generated sitemap verification failed. No live push.'; exit 1; }
# When explicitly enabled, the finished staging output must match the exported country source.
# Keep this after all overlays and before touching the live repository.
if [ "${WMM_EXPORT_PREFLIGHT:-off}" = "required" ]; then
  python3 tools/check_build_consistency.py --export-dir export/countries --public-dir cf/public --min-researched "${WMM_EXPORT_MIN_RESEARCHED:-1}" || {
    echo "STOP: generated pages do not match export data; nothing published."
    exit 1
  }
fi
# Mandatory release-output sanity check, even if optional country freshness gate is off.
python3 tools/check_public_fixture_leak.py cf/public || { echo "STOP: invalid or synthetic public assets; live branch unchanged."; exit 1; }
cd /home/claude/govradar-live
git fetch -q origin refs/heads/live:refs/remotes/origin/live
# Mandatory P0 compare against the JUST-FETCHED origin/live baseline.
# The optional export freshness policy may be OFF, but losing 216 previously
# published country/region briefs must never silently pass.
python3 /home/claude/site/tools/check_country_release_parity.py \
  --candidate /home/claude/site/cf/public \
  --baseline-repo /home/claude/govradar-live \
  --baseline-ref origin/live --min-baseline 216 || {
    echo "STOP: country content loss / date rollback / unverifiable baseline; live worktree unchanged"
    exit 1
  }
[ "$(git rev-parse origin/live)" = "$LIVE_SEEN" ] || { echo "STOP: 비교한 뒤 live 가 바뀜 — 다음 회차에 다시"; exit 1; }
git reset -q --soft origin/live
rm -rf public functions && cp -a /home/claude/site/cf/public /home/claude/site/cf/functions .
mkdir -p ops && cp /home/claude/site/cf/ops/kept_live.json ops/kept_live.json
git add -A
# Guard (2026-11-21): live 브랜치에만 있는 파일(다른 작업이 live에 직접 올린 기능)이 지워지면 게시를 멈춘다.
D=$(git diff --cached --diff-filter=D --name-only | head -5 || true)
if [ -n "$D" ] && [ -z "$ALLOW_LIVE_DELETE" ]; then echo "STOP: live 전용 파일 삭제 감지 — src에 먼저 반영 필요: $D"; git reset -q; exit 1; fi
if git diff --cached --quiet; then echo "변경 없음"; exit 0; fi
bash /home/claude/site/tools/leak_check.sh public functions || { git reset -q; exit 1; }   # 커밋·푸시 전 비밀값 검사(fail closed)
git rev-parse origin/live > /home/claude/site/private/live_before.txt   # 되돌리기 기준점
if [ "${PUBLISH_DRY_RUN:-0}" = "1" ]; then echo "DRY RUN — live 브랜치에 올리지 않음"; git diff --cached --stat | tail -3; git reset -q; exit 0; fi
git commit -qm "${1:-사이트 업데이트}

WMM-Publish: full

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01NTgYhkF5aJdTG9EAqpbL7Z"
git push -q origin live && git rev-parse HEAD > /home/claude/site/private/live_pushed.txt && git log --oneline -1
