#!/bin/bash
# Staging only. Preserve validated country rows on explicit partial result;
# an unexpected/fatal result restores the whole pre-overlay snapshot and stops.
set -Eeuo pipefail
cd "$1"
[ -d export/countries ] || { echo "STOP: export snapshot missing"; exit 1; }
mkdir -p private
rm -rf private/lastgood
mkdir -p private/lastgood
cp -a export private/lastgood/export
if [ -d src/i18n_data ]; then cp -a src/i18n_data private/lastgood/i18n_data; fi
rc=0
python3 tools/country_overlay.py apply || rc=$?
case "$rc" in
  0) echo "country_overlay=ok" >> private/setup_status.txt ;;
  3)
    echo "country_overlay=PARTIAL (verified rows retained; rejected rows held)" >> private/setup_status.txt
    echo "country overlay PARTIAL — validated rows retained; mandatory release parity still required"
    ;;
  *)
    rm -rf export
    cp -a private/lastgood/export export
    rm -rf src/i18n_data
    if [ -d private/lastgood/i18n_data ]; then
      mkdir -p src
      cp -a private/lastgood/i18n_data src/i18n_data
    fi
    diff -qr private/lastgood/export export >/dev/null
    if [ -d private/lastgood/i18n_data ]; then
      diff -qr private/lastgood/i18n_data src/i18n_data >/dev/null
    else
      [ ! -e src/i18n_data ]
    fi
    echo "country_overlay=FAILED (restored; publish blocked)" >> private/setup_status.txt
    echo "STOP: fatal country overlay; pre-overlay snapshot restored"
    exit 1
    ;;
esac
