#!/usr/bin/env python3
"""Offline 193-country + 23-region x 40-sector WDI evidence join.

Reads a *previously collected* official World Bank WDI JSON artifact.
Adds exact-geography, original-year contextual observations to sector routes.
No network, paid API, source data modification, inference, or publication.
An indicator context is NOT a verified sector market size or opportunity.
"""
import argparse
import datetime as dt
import json
import math
import os
import tempfile
from pathlib import Path

from wmm_industry_routes import make
from wmm_industry_wdi import INDICATORS, endpoint

ROOT = Path(__file__).resolve().parents[1]
SOURCE_STATUS = "SOURCE_OBSERVATIONS_NOT_INDEPENDENTLY_VERIFIED"
CONTEXT_STATUS = "OFFICIAL_SOURCE_CONTEXT_NOT_SECTOR_FACT"
VALID_STATES = ("SOURCE_RESPONSE_OK", "DELAYED", "FAILED")


def assemble(catalog, statistics, year=None):
    """The sole join key is the EXACT official ISO geography identifier.

    A parent country series may never populate a region, even if an
    explicitly matched regional series is missing. Source-status checks
    are separate from the year of the original observation.
    """
    year = year or dt.datetime.now(dt.timezone.utc).year
    if statistics.get("source") != "World Bank WDI" or statistics.get("status") != SOURCE_STATUS:
        raise ValueError("unreviewed WDI source/artifact status")
    if catalog.get("status") != "REFERENCE_ROUTING_NOT_LIVE_COLLECTION":
        raise ValueError("country-industry routes not in review state")
    sectors = catalog["sectors"]
    if len(sectors) != 40 or len({s["id"] for s in sectors}) != 40:
        raise ValueError("sector taxonomy changed")
    countries = catalog["countries"]
    if len(countries) != 216 or len({x for x in countries}) != 216:
        raise ValueError("193+23 geography review scope changed")
    raw = statistics.get("indicators")
    if not isinstance(raw, dict) or set(raw) - set(INDICATORS):
        raise ValueError("unrecognized World Bank indicator payload")
    observations = {geo: {s["id"]: [] for s in sectors} for geo in countries}
    for code, (label, unit, sector_ids) in INDICATORS.items():
        item = raw.get(code)
        if item is None:
            continue  # Missing source call is NOT a zero or confirmed absence.
        if not isinstance(item, dict) or item.get("status") not in VALID_STATES:
            raise ValueError("invalid WDI source status")
        if item.get("related_industries") != sector_ids:
            raise ValueError("WDI indicator-sector relationship drift")
        source_state = item["status"]
        values = item.get("observations") or {}
        if not isinstance(values, dict):
            raise ValueError("invalid WDI observations mapping")
        # FAILED must NEVER claim retained source values as new evidence.
        if source_state == "FAILED":
            continue
        for geo, v in values.items():
            if geo not in countries:  # Ignore aggregates / unknown country codes.
                continue
            if not isinstance(v, dict):
                raise ValueError("invalid individual observation")
            value, recorded_year = v.get("value"), v.get("year")
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or type(recorded_year) is not int or not 1960 <= recorded_year <= year):
                raise ValueError("invalid observation value or year")
            item_out = {
                "indicator": code,
                "label": label,
                "value": value,
                "unit": unit,
                "year": recorded_year,
                "source_url": endpoint(code),
                "source_last_success": item.get("last_success"),
                "source_state": source_state,
                "provenance": ("SOURCE_FETCHED_NOT_INDEPENDENTLY_VERIFIED"
                               if source_state == "SOURCE_RESPONSE_OK"
                               else "LAST_GOOD_SOURCE_DELAYED_NOT_FRESH"),
            }
            for sector_id in sector_ids:
                observations[geo][sector_id].append(item_out)
    result = {}
    context_pairs = 0
    delayed_pairs = 0
    for geo, row in countries.items():
        rows = []
        for sector in sectors:
            sid = sector["id"]
            evidence = observations[geo][sid]
            if evidence:
                context_pairs += 1
                if all(x["source_state"] == "DELAYED" for x in evidence):
                    delayed_pairs += 1
            rows.append({
                "sector": sid,
                "official_statistics_context": evidence,
                "status": CONTEXT_STATUS if evidence else "NO_MATCHED_OFFICIAL_OBSERVATION",
                "sector_market_size_verified": False,
                "independent_fact_check_passed": False,
            })
        result[geo] = {
            "scope": row["kind"],
            "parent": row["parent"],
            "industries": rows,
        }
    pairs = len(countries) * len(sectors)
    return {
        "schema": 1,
        "status": "OFFLINE_REVIEW_NOT_PUBLISHED",
        "wdi_source": SOURCE_STATUS,
        "wdi_checked_at": statistics.get("checked_at"),
        "source_information": "World Bank WDI observations; not a forecast, sector size, or independently corroborated country-sector fact",
        "coverage": {
            "countries": 193, "regions": 23,
            "industry_count": 40,
            "country_sector_pairs": pairs,
            "pairs_with_official_wdi_context": context_pairs,
            "pairs_with_only_delayed_context": delayed_pairs,
            "pairs_without_wdi_context": pairs - context_pairs,
            "independent_verified_sector_pairs": 0,
        },
        "countries": result,
    }


def write_atomic(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".wmm-industry-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, separators=(",", ":"))
            stream.write("\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--statistics", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.statistics.is_file():
        parser.error("previously collected WDI statistics artifact required")
    data = json.loads(args.statistics.read_text(encoding="utf-8"))
    out = assemble(make(ROOT), data)
    write_atomic(args.output, out)
    cov = out["coverage"]
    print("WMM country-industry OFFLINE review only:",
          cov["country_sector_pairs"], "pairs,",
          cov["pairs_with_official_wdi_context"], "WDI contextual pairs,",
          cov["independent_verified_sector_pairs"], "independently verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
