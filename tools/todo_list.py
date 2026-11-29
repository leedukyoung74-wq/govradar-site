#!/usr/bin/env python3
"""Generate a complete, separate 193-country / 23-region refresh queue.

Published at /data/todo.json by the existing site builder. This file DOES NOT
change country facts, assert source verification, or invoke paid AI services.
Usage: python3 tools/todo_list.py cf/public
"""
import datetime
import json
import os
import sys


def _read_list(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _read_record(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _row(iso, name_ko, name_en, slug, pub, *, parent=None, kind=None):
    record = _read_record(os.path.join(pub, "data", "c", iso + ".json"))
    updated = record.get("updated", "") if record else ""
    row = {
        "iso": iso,
        "updated": updated if isinstance(updated, str) else "",
        "name_ko": name_ko or "",
        "name_en": name_en or "",
        "slug": slug or "",
        "leader_now": record.get("leader", "") if record else "",
        "page": f"https://radar.wmm-hoa.com/ko/{slug}/" if slug else "",
        "missing_record": record is None,
    }
    if parent is None:
        row["auto_facts"] = f"https://radar.wmm-hoa.com/api/cfacts?iso={iso}&l=en"
    else:
        # Subnational records do not necessarily have a Wikidata/World Bank
        # country-level authority: never fake an auto_facts comparison.
        row["parent"] = parent
        row["type"] = kind or ""
    return row


def main(pub):
    countries = _read_list(os.path.join(pub, "data", "countries.json"))
    regions = _read_list(os.path.join(pub, "data", "regions.json"))
    country_rows, region_rows = [], []
    country_seen, region_seen = set(), set()
    for m in countries:
        if not isinstance(m, dict):
            continue
        iso = m.get("iso")
        if not isinstance(iso, str) or len(iso) != 2 or iso in country_seen:
            continue
        country_seen.add(iso)
        names = m.get("names") or {}
        country_rows.append(_row(iso, names.get("ko"), names.get("en"),
                                 m.get("slug"), pub))
    for m in regions:
        if not isinstance(m, dict):
            continue
        iso = m.get("code") or m.get("iso")
        if not isinstance(iso, str) or "-" not in iso or iso in region_seen:
            continue
        region_seen.add(iso)
        region_rows.append(_row(iso, m.get("ko"), m.get("en"),
                                m.get("slug"), pub, parent=m.get("parent"),
                                kind=m.get("type")))
    # Missing content gets priority without inventing an update timestamp.
    country_rows.sort(key=lambda r: (r["updated"], r["iso"]))
    region_rows.sort(key=lambda r: (r["updated"], r["iso"]))
    today = datetime.datetime.now(datetime.timezone(
        datetime.timedelta(hours=9))).date()
    threshold = (today - datetime.timedelta(days=14)).isoformat()

    def stale(rows):
        return sum(1 for r in rows
                   if r["updated"] and r["updated"] < threshold)

    output = {
        "generated": today.isoformat(),
        "how": ("Review every region and country separately; prioritize missing "
                "records and country leader discrepancies. ChatGPT researches "
                "source-backed changes, Claude validates before any publish. "
                "No automatic content timestamp updates."),
        "stale_over_14_days": stale(country_rows),
        "stale_regions_over_14_days": stale(region_rows),
        "total_countries": len(country_rows),
        "total_regions": len(region_rows),
        "missing_country_records": sum(r["missing_record"] for r in country_rows),
        "missing_region_records": sum(r["missing_record"] for r in region_rows),
        "queue_complete": (len(country_rows) == 193 and len(region_rows) == 23
                           and not any(r["missing_record"] for r in country_rows + region_rows)),
        "countries": country_rows,
        "regions": region_rows,
    }
    os.makedirs(os.path.join(pub, "data"), exist_ok=True)
    with open(os.path.join(pub, "data", "todo.json"), "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=1)
    print("todo_list:", len(country_rows), "countries,", len(region_rows),
          "regions; stale", output["stale_over_14_days"], "/",
          output["stale_regions_over_14_days"])
    if not output["queue_complete"]:
        print("todo_list WARNING: incomplete catalog or missing country/region "
              "data; inspect missing counts before claiming coverage", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cf/public")
