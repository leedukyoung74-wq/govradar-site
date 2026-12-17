#!/bin/bash
# Fail closed on missing key in CI, unreadable files, symlinks and secret matches.
# Keep the secret in the environment; never pass it on a process command line.
set -Eeuo pipefail
if [ -z "${WMM_LEAK_KEY:-}" ]; then
  if [ "${CI:-}" = "true" ]; then echo "STOP: leak check key not provided in CI"; exit 1; fi
  echo "leak_check: skipped (local run without key)"; exit 0
fi
python3 - "$@" <<'PY'
import os
import stat
import sys
from pathlib import Path

def stop(reason):
    print("STOP: " + reason)
    raise SystemExit(1)

key = os.environ["WMM_LEAK_KEY"].encode("utf-8")
if len(sys.argv) < 2:
    stop("leak check target missing")
def scan(path):
    mode = path.lstat().st_mode
    if path.name in {"master.key", ".vault_sha", "private"}:
        stop("private file in publish candidate")
    if stat.S_ISLNK(mode):
        stop("symlink in publish candidate")
    if stat.S_ISDIR(mode):
        for child in path.iterdir():
            scan(child)
    elif stat.S_ISREG(mode):
        tail = b""
        with path.open("rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                joined = tail + chunk
                if key in joined:
                    stop("secret value found in publish candidate")
                tail = joined[-(len(key)-1):] if len(key)>1 else b""
    else:
        stop("unsupported file in publish candidate")
try:
    for root in sys.argv[1:]:
        scan(Path(root))
except (OSError, ValueError, RecursionError):
    stop("candidate scan incomplete")
print("leak_check: ok")
PY
