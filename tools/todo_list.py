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
    translations = record.get("i18n") if record else None
    translations = translations if isinstance(translations, dict) else {}
    missing_languages = []
    if not record or not isinstance(record.get("en"), dict) or not record["en"]:
        missing_languages.append("en")
    for lang in ("es", "fr", "ar", "vi", "id"):
        if not isinstance(translations.get(lang), dict) or not translations[lang]:
            missing_languages.append(lang)
    row = {
        "iso": iso,
        "updated": updated if isinstance(updated, str) else "",
        "name_ko": name_ko or "",
        "name_en": name_en or "",
        "slug": slug or "",
        "leader_now": record.get("leader", "") if record else "",
        "page": f"https://radar.wmm-hoa.com/ko/{slug}/" if slug else "",
        "missing_record": record is None,
        "record_identity_matches": bool(record and record.get("iso") == iso),
        "missing_translation_payloads": missing_languages,
        "translation_payload_presence_only": True,
    }
    if parent is None:
        row["auto_facts"] = f"https://radar.wmm-hoa.com/api/cfacts?iso={iso}&l=en"
    else:
        # Subnational records do not necessarily have a Wikidata/World Bank
        # country-level authority: never fake an auto_facts comparison.
        row["parent"] = parent
        row["type"] = kind or ""
    return row


def freshness(row, today):
    if row.get("missing_record"):
        return "MISSING"
    try:
        day = datetime.date.fromisoformat(row.get("updated", ""))
        if day.isoformat() != row["updated"] or day > today:
            return "INVALID_DATE"
    except (TypeError, ValueError):
        return "INVALID_DATE"
    return "STALE" if (today - day).days > 14 else "CURRENT"


def main(pub, require_complete=False):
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
    today = datetime.datetime.now(datetime.timezone(
        datetime.timedelta(hours=9))).date()
    threshold = (today - datetime.timedelta(days=14)).isoformat()
    priority = {"MISSING": 0, "INVALID_DATE": 1, "STALE": 2, "CURRENT": 3}
    for rows in (country_rows, region_rows):
        for row in rows:
            row["freshness_status"] = freshness(row, today)
        rows.sort(key=lambda r: (priority[r["freshness_status"]], r["updated"], r["iso"]))

    def stale(rows):
        return sum(r["freshness_status"] == "STALE" for r in rows)

    def backlog(rows):
        return sum(r["freshness_status"] != "CURRENT" for r in rows)

    output = {
        "generated": today.isoformat(),
        "freshness_as_of": today.isoformat(),
        "stale_before": threshold,
        "country_refresh_backlog": backlog(country_rows),
        "region_refresh_backlog": backlog(region_rows),
        "invalid_country_dates": sum(r["freshness_status"] == "INVALID_DATE" for r in country_rows),
        "invalid_region_dates": sum(r["freshness_status"] == "INVALID_DATE" for r in region_rows),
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
                           and all(r["record_identity_matches"] for r in country_rows + region_rows)),
        "missing_translation_payloads_by_language": {
            lang: sum(lang in r["missing_translation_payloads"] for r in country_rows + region_rows)
            for lang in ("en", "es", "fr", "ar", "vi", "id")
        },
        "translation_quality_verified": False,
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


    if require_complete and (not output["queue_complete"] or output["invalid_country_dates"] or output["invalid_region_dates"]):
        print("STOP: incomplete or invalid country/region queue", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pub", nargs="?", default="cf/public")
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    sys.exit(main(args.pub, require_complete=args.require_complete))
