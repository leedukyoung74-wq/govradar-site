#!/bin/bash
# Transaction boundary for local country and translation updates; never publishes.
set -Eeuo pipefail
cd -- "$1"
if [ -L private ] || [ -L src ]; then
  echo 'country_overlay=BLOCKED_UNSAFE_BASELINE'
  exit 1
fi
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
