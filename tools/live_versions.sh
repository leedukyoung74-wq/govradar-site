#!/bin/bash
# Fetch the two versions tools/keep_live_edits.py compares: DIR/base (last full publish) and DIR/live (published now).
# Prints the live commit it used. Read only: nothing is pushed. Any doubt is a failure, so the publish stops.
set -Eeuo pipefail
OUT="$1"; REPO="${2:-/home/claude/govradar-live}"
FIRST_FULL_PUBLISH=3fed42cd77432041ef4765d43b575f66c03be9eb   # last full publish before this record existed (2026-12-01)
URL=$(git -C "$REPO" remote get-url origin)
MARK="$OUT/.wmm_live_versions"      # only a folder this script made itself is ever cleaned
if [ -e "$OUT" ] && [ ! -f "$MARK" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ]; then echo "STOP: $OUT holds files this script did not make" >&2; exit 1; fi
mkdir -p "$OUT"; touch "$MARK"; rm -rf "${OUT:?}/base" "${OUT:?}/live" "${OUT:?}/base_lang" "${OUT:?}/git" "${OUT:?}/files"; mkdir "$OUT/base" "$OUT/live"
git init -q --bare "$OUT/git"
git -C "$OUT/git" fetch -q --filter=tree:0 "$URL" refs/heads/live:refs/heads/seen
LIVE=$(git -C "$OUT/git" rev-parse seen)
BASE=$(git -C "$OUT/git" log -1 --format=%H --grep='^WMM-Publish: full$' seen)
[ -n "$BASE" ] || BASE=$FIRST_FULL_PUBLISH
git -C "$OUT/git" merge-base --is-ancestor "$BASE" "$LIVE"
git init -q --bare "$OUT/files"
git -C "$OUT/files" fetch -q --depth 1 "$URL" "$BASE"; git -C "$OUT/files" archive "$BASE" public functions | tar x -C "$OUT/base"
git -C "$OUT/files" fetch -q --depth 1 "$URL" "$LIVE"; git -C "$OUT/files" archive "$LIVE" | tar x -C "$OUT/live"
rm -rf "${OUT:?}/git" "${OUT:?}/files"
echo "$LIVE"
