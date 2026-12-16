#!/usr/bin/env python3
"""Offline fallback routing: select official review paths, never substitute data.

A reference or same-dataset candidate is not an approved alternate collector.
No network calls are made, including during rate limits or access restrictions.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import source_health as sh
import source_health_state as state

ROOT = Path(__file__).resolve().parents[1]
RELATIONS = {"SAME_DATASET_CANDIDATE", "METADATA_ONLY", "RELATED_PORTAL"}
EVIDENCE = {"OFFICIAL_METADATA_READBACK", "EXISTING_REGISTRY_LICENSE_REFERENCE"}
IDENTITY = {"procurement_notice": ["notice_id"], "project_pipeline": ["project_id"]}
RECOVERY = {
    "RATE_LIMIT_DEFERRED": "WAIT_FOR_ORIGINAL_HOST_COOLDOWN",
    "ACCESS_RESTRICTED": "ACCESS_POLICY_REVIEW",
    "TLS_VERIFICATION_FAILED": "TLS_REVIEW_NO_BYPASS",
    "REDIRECT_REVIEW_REQUIRED": "REDIRECT_REVIEW_NO_BYPASS",
    "POLICY_HOLD": "PERMISSION_REVIEW",
    "NOT_FOUND": "LOCATE_OFFICIAL_REPLACEMENT",
    "OFFLINE_NOT_CHECKED": "NO_FRESH_CHECK",
}
# Exact verified reference URLs, not arbitrary URLs from the input report.
ALLOWED = {
    "INT-WB-NOTICES": {
        "https://financesone.worldbank.org/procurement-notice/DS00979": ("SAME_DATASET_CANDIDATE", ["notice_id"]),
        "https://datacatalog.worldbank.org/search/dataset/0037776/procurement-notice": ("METADATA_ONLY", []),
    },
    "INT-WB-PIPELINE": {
        "https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations": ("METADATA_ONLY", []),
        "https://projects.worldbank.org/": ("RELATED_PORTAL", ["project_id"]),
    },
}


def base(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path, "", ""))


def validate_routes(config, registry):
    if config.get("schema") != "wmm.fallback_routes.v1" or set(config) != {"schema", "routes"}:
        raise ValueError("invalid fallback schema")
    by_id = {r["id"]: r for r in registry}
    if len(by_id) != len(registry):
        raise ValueError("duplicate registry id")
    known = {p[0]: p[1] for p in sh.PILOT}
    seen = set()
    for r in config["routes"]:
        if set(r) != {"source_id", "primary", "record_kind", "alternates"}:
            raise ValueError("unexpected route fields")
        sid = r["source_id"]
        if sid in seen or sid not in known:
            raise ValueError("unknown or duplicate primary")
        seen.add(sid)
        if r["primary"] != base(known[sid]) or by_id.get(sid, {}).get("url") != r["primary"]:
            raise ValueError("primary registry mismatch")
        expected_kind = "procurement_notice" if sid == "INT-WB-NOTICES" else "project_pipeline"
        if r["record_kind"] != expected_kind:
            raise ValueError("record kind mismatch")
        urls = set()
        for a in r["alternates"]:
            if set(a) != {"url", "relationship", "identity_keys", "evidence", "review"}:
                raise ValueError("unexpected alternate fields")
            url = a["url"]
            if not sh.safe_url(url) or url in urls or urlsplit(url).hostname == urlsplit(r["primary"]).hostname:
                raise ValueError("unsafe, duplicate or same-host alternate")
            urls.add(url)
            if ALLOWED[sid].get(url) != (a["relationship"], a["identity_keys"]):
                raise ValueError("alternate route identity or type mismatch")
            if a["relationship"] not in RELATIONS or a["evidence"] not in EVIDENCE:
                raise ValueError("unrecognized evidence")
            if not isinstance(a["review"], str) or not a["review"]:
                raise ValueError("review requirement missing")
        if urls != set(ALLOWED[sid]):
            raise ValueError("missing approved reference route")
    if seen != set(known):
        raise ValueError("incomplete primary mapping")


def plan(config, registry, health, now):
    validate_routes(config, registry)
    generated = state.validate_report(health)
    if now < generated:
        raise ValueError("future health report")
    approved = {p[0] for p in sh.approved_pilot(registry)}
    out = []
    for r in config["routes"]:
        sid = r["source_id"]
        h = health["sources"][sid]
        until = sh.host_defer_until(health["sources"], h["url"], now)
        status = h["status"]
        if sid not in approved:
            action = "PERMISSION_REVIEW"
        elif until:
            action = "WAIT_FOR_ORIGINAL_HOST_COOLDOWN"
        elif status == "API_SHAPE_MATCH":
            # Weekly check: a shape match older than eight days is not fresh.
            last = state.clock(h["last_shape_match_at"])
            action = "KEEP_PRIMARY_SHAPE_CHECK_ONLY" if now-last <= dt.timedelta(days=8) else "REVIEW_STALE_PRIMARY"
        else:
            action = RECOVERY.get(status, "REVIEW_PRIMARY_FAILURE")
        # Even an apparently healthy endpoint cannot be used as a replacement
        # for another record type. Route selection is evidence review only.
        alternates = [] if action == "KEEP_PRIMARY_SHAPE_CHECK_ONLY" else [
            {**a, "selected_for_review": True, "network_allowed": False,
             "automatic_substitution_allowed": False, "publication_approved": False}
            for a in r["alternates"]
        ]
        out.append({"source_id": sid, "record_kind": r["record_kind"],
                    "primary_status": status, "primary_action": action,
                    "primary_defer_until": until, "last_shape_match_at": h.get("last_shape_match_at"),
                    "alternates": alternates, "retain_last_good": True,
                    "automatic_substitution_allowed": False, "publication_approved": False})
    return {"schema": "wmm.fallback_plan.v1", "generated_at": sh.stamp(now),
            "health_report_generated_at": health["generated_at"], "routes": out,
            "network_requests": 0, "automatic_substitutions": 0, "publication_approved": False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--health-report", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))
    result = plan(load(ROOT/"tools/sources/fallback_routes.json"),
                  load(ROOT/"tools/sources/registry.json"), load(a.health_report), dt.datetime.now(sh.UTC))
    sh.atomic_write(a.output, result)
    print("FALLBACK_PLAN", json.dumps({"routes": len(result["routes"]),
          "review_candidates": sum(len(r["alternates"]) for r in result["routes"]),
          "network_requests": 0, "automatic_substitutions": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
