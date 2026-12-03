#!/usr/bin/env python3
"""Merge the daily six-agency feed with a concurrent USGS fast update.

Used only after a rejected non-fast-forward data-branch push. The latest remote
file is authoritative for fast USGS updates; the freshly collected daily file
is authoritative for other agencies ONLY if its aggregate check is newer.
No APIs, credentials, or external commands are used by this module.
"""
import copy
import datetime as dt
import json
import os
from pathlib import Path
import sys
import tempfile


def kst_stamp(value):
    if not value:
        return ""
    if not isinstance(value, str):
        raise ValueError("invalid official feed timestamp")
    parsed=dt.datetime.strptime(value, "%Y-%m-%dT%H:%M")
    if parsed.strftime("%Y-%m-%dT%H:%M") != value:
        raise ValueError("noncanonical official timestamp")
    return value


def merge(remote, collected):
    for name, src in (("remote", remote), ("collected", collected)):
        if not isinstance(src, dict) or not isinstance(src.get("sources"), dict) or not isinstance(src.get("items"), dict):
            raise ValueError(f"{name} official feed has invalid structure")
        if not src["sources"] or not src["items"]:
            raise ValueError(f"{name} official feed is unexpectedly empty")

    remote_checked = kst_stamp(remote.get("checked"))
    daily_checked = kst_stamp(collected.get("checked"))
    if not remote_checked or not daily_checked:
        raise ValueError("missing daily official check timestamp")

    result = copy.deepcopy(remote)
    new_daily = daily_checked > remote_checked
    if new_daily:
        result["checked"] = daily_checked
        result["v"] = collected.get("v", result.get("v", 1))

    for source, status in collected["sources"].items():
        if not isinstance(status, dict):
            raise ValueError("invalid source status")
        remote_status = remote["sources"].get(source)
        if remote_status is not None and not isinstance(remote_status, dict):
            raise ValueError("invalid remote source status")
        previous = remote_status or {}
        remote_ok = kst_stamp(previous.get("last_ok"))
        daily_ok = kst_stamp(status.get("last_ok"))
        if source == "usgs":
            # The heartbeat describes an attempt; it cannot select data by itself.
            remote_seen = max(kst_stamp(remote.get("usgs_fast_checked")), remote_ok, remote_checked if previous.get("ok") is False else "")
            daily_seen = max(kst_stamp(collected.get("usgs_fast_checked")), daily_ok, daily_checked if status.get("ok") is False else "")
            use_daily = daily_seen > remote_seen or remote_status is None
        else:
            use_daily = new_daily or remote_status is None

        # Pick attempt status and last successful payload independently. A failed
        # daily poll may have retained an old local copy while the remote fast
        # publisher obtained a newer result. Never replace that newer payload.
        newer_payload = daily_ok > remote_ok or remote_status is None
        if newer_payload:
            if source != "swpc":
                if not isinstance(collected["items"].get(source), list):
                    raise ValueError(f"invalid or missing items for {source}")
                result["items"][source] = copy.deepcopy(collected["items"][source])
            else:
                result["space"] = copy.deepcopy(collected.get("space"))
        if use_daily or newer_payload:
            chosen = copy.deepcopy(status if use_daily else previous)
            data_status = status if newer_payload else previous
            chosen["last_ok"] = data_status.get("last_ok")
            if "n" in data_status:
                chosen["n"] = data_status["n"]
            # An older success cannot supersede newer known-good evidence.
            # Ambiguous status is deliberately not promoted to success.
            if use_daily and status.get("ok") is True and daily_ok < remote_ok:
                chosen["ok"] = previous.get("ok")
                for key in ("err", "http_status"):
                    if key in previous: chosen[key] = previous[key]
            result["sources"][source] = chosen
    # Never erase a fast-update heartbeat during a slower daily collection.
    result["usgs_fast_checked"] = max(
        kst_stamp(remote.get("usgs_fast_checked")),
        kst_stamp(collected.get("usgs_fast_checked")),
    ) or remote.get("usgs_fast_checked", "")
    return result


def write_atomic(path, result):
    fd, temp = tempfile.mkstemp(prefix=".govradar-merge-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(result, out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main(current_path, collected_path):
    current = Path(current_path)
    published = json.loads(current.read_text(encoding="utf-8"))
    newly_collected = json.loads(Path(collected_path).read_text(encoding="utf-8"))
    result = merge(published, newly_collected)
    write_atomic(current, result)
    print(json.dumps({
        "status": "MERGED",
        "daily_checked": result.get("checked"),
        "usgs_fast_checked": result.get("usgs_fast_checked", ""),
        "source_count": len(result["sources"]),
    }))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: merge_official_sources.py REMOTE_OFFICIAL_JSON COLLECTED_OFFICIAL_JSON")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
