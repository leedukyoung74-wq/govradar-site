#!/usr/bin/env python3
"""Read-only country/region refresh ledger from existing public todo snapshot.

Run locally: python tools/country_refresh_ledger.py todo.json --as-of YYYY-MM-DD
Optional --previous previous-todo.json compares stored record dates, not actual
publication timestamps. No network, credentials, paid model, or publication.
The JSON output deliberately omits leader names and research/member content.
"""
import argparse
import collections
import datetime as dt
import json
import re
from pathlib import Path

ISO = re.compile(r"[A-Z]{2}")
REGION = re.compile(r"[A-Z]{2}-[A-Z0-9]{2,6}")
KST = dt.timezone(dt.timedelta(hours=9))


def parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        day = dt.date.fromisoformat(value)
        return day if day.isoformat() == value else None
    except ValueError:
        return None


def index(snapshot):
    if not isinstance(snapshot, dict):
        raise ValueError("invalid snapshot")
    rows = {}
    for key, pattern, kind, expected in (
        ("countries", ISO, "country", 193), ("regions", REGION, "region", 23)
    ):
        values = snapshot.get(key)
        if not isinstance(values, list) or len(values) != expected:
            raise ValueError("incomplete " + key + " catalogue")
        for row in values:
            code = row.get("iso") if isinstance(row, dict) else None
            if not isinstance(code, str) or not pattern.fullmatch(code) or code in rows:
                raise ValueError("invalid or duplicate catalogue code")
            rows[code] = (kind, row)
    return rows


def build(snapshot, today, previous=None, country_daily=16, region_daily=2):
    if not isinstance(today, dt.date) or country_daily < 1 or region_daily < 1:
        raise ValueError("invalid planning input")
    current = index(snapshot)
    past = index(previous) if previous is not None else {}
    if previous is not None and set(current) != set(past):
        raise ValueError("catalogue membership changed; review separately")
    generated = parse_date(snapshot.get("generated"))
    ledger = []
    for code, (kind, row) in current.items():
        day = parse_date(row.get("updated"))
        old = parse_date(past[code][1].get("updated")) if code in past else None
        if row.get("missing_record"):
            status, age = "MISSING", None
        elif day is None or day > today:
            status, age = "INVALID_DATE", None
        else:
            age = (today - day).days
            status = "STALE" if age > 14 else "CURRENT_DATE_ONLY"
        movement = "UNKNOWN"
        if day and old and day <= today and old <= today:
            movement = "DATE_ADVANCED" if day > old else "DATE_REGRESSED" if day < old else "DATE_UNCHANGED"
        ledger.append({
            "iso": code, "type": kind, "last_public_record_date": day.isoformat() if day else None,
            "age_days": age, "freshness_status": status, "snapshot_date_movement": movement,
            "queue_stage": "QUEUED" if status != "CURRENT_DATE_ONLY" else "NOT_DUE",
            "pipeline_stage": "UNKNOWN", "last_source_check": None,
            "last_successful_QA": None, "last_encrypted_handoff": None,
            "last_live_publish": None, "leader_status": "UNKNOWN",
            "failure_reason": "PIPELINE_EVIDENCE_NOT_PROVIDED",
        })
    rank = {"MISSING": 0, "INVALID_DATE": 1, "STALE": 2, "CURRENT_DATE_ONLY": 3}
    ledger.sort(key=lambda r: (rank[r["freshness_status"]], -(r["age_days"] or 0), r["iso"]))
    counters = {kind: dict(collections.Counter(r["freshness_status"] for r in ledger if r["type"] == kind))
                for kind in ("country", "region")}
    queues = {kind: [r["iso"] for r in ledger if r["type"] == kind and r["queue_stage"] == "QUEUED"]
              for kind in ("country", "region")}
    selected = queues["country"][:country_daily]
    return {"as_of": today.isoformat(), "snapshot_generated": generated.isoformat() if generated else None,
            "snapshot_generation_status": "CURRENT" if generated == today else "STALE_OR_UNKNOWN",
            "scope": "PUBLIC_SNAPSHOT_ONLY_NOT_LIVE_READBACK_OR_CONTENT_QA",
            "counts": counters, "total": len(ledger), "country_backlog": len(queues["country"]),
            "region_backlog": len(queues["region"]), "date_regressions": [r["iso"] for r in ledger if r["snapshot_date_movement"] == "DATE_REGRESSED"],
            "plan": {"country_batches": [selected[i:i+4] for i in range(0,len(selected),4)],
                     "regions": queues["region"][:region_daily], "planned_not_completed": True},
            "records": ledger}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path); p.add_argument("--previous", type=Path)
    p.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.datetime.now(KST).date())
    p.add_argument("--countries", type=int, default=16); p.add_argument("--regions", type=int, default=2)
    args = p.parse_args()
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    out = build(read(args.snapshot), args.as_of, read(args.previous) if args.previous else None, args.countries, args.regions)
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
