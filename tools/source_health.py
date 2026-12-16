#!/usr/bin/env python3
"""Common source-health engine. Offline catalog inventory by default.

Only explicitly approved, existing public API routes can be probed.
An API shape match is not a semantic review or publication authorization.
No credentials, HTML crawling, automatic redirects, or raw response storage.
"""
import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import os
import pathlib
import socket
import ssl
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = "wmm.source_health.v1"
MAX_BYTES = 512 * 1024
TIMEOUT = 12
MAX_ATTEMPTS = 2
UTC = dt.timezone.utc

# Exact request allowlist, derived from existing public World Bank collectors.
# The registry must independently retain its official/no-auth/reuse/PASS status.
PILOT = (
    ("INT-WB-NOTICES", "https://search.worldbank.org/api/v2/procnotices?format=json&rows=1&os=0", "procnotices", list),
    ("INT-WB-PIPELINE", "https://search.worldbank.org/api/v2/projects?format=json&rows=1&os=0", "projects", dict),
)


def stamp(now):
    return now.astimezone(UTC).isoformat(timespec="seconds")


def safe_url(url):
    try:
        p = urllib.parse.urlsplit(url)
        if (p.scheme != "https" or not p.hostname or p.username is not None
                or p.password is not None or p.port is not None or p.fragment
                or any(ord(c) < 33 for c in url)
                or "\\" in url or p.hostname.endswith(".")
                or any(k.lower() in {"api_key", "apikey", "api-key", "token", "secret", "password", "access_token"}
                       for k, _ in urllib.parse.parse_qsl(p.query, keep_blank_values=True))):
            return False
        try:
            ipaddress.ip_address(p.hostname)
            return False
        except ValueError:
            return "." in p.hostname and p.hostname.lower() != "localhost"
    except (ValueError, TypeError, AttributeError):
        return False


def inventory(catalog, registry):
    if catalog.get("schema") != "wmm.source.directory.v1":
        raise ValueError("invalid catalog schema")
    places = [p[0] for p in catalog["places"]]
    if len(places) != 216 or len(set(places)) != 216:
        raise ValueError("country/region coverage changed")
    ids = [r["id"] for r in registry]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate registry id")
    counts = Counter()
    by_place = Counter()
    urls = set()
    pairs = set()
    duplicate_pairs = 0
    for row in catalog["rows"]:
        if not isinstance(row, list) or len(row) != 5:
            raise ValueError("invalid directory row")
        iso, category, title, url, status = row
        if iso not in set(places) | {"GLOBAL"} or not all(isinstance(v, str) and v for v in row):
            raise ValueError("invalid directory fields")
        by_place[iso] += 1
        counts[status] += 1
        if not safe_url(url):
            counts["unsafe_url_review"] += 1
        urls.add(url)
        pair = (iso, url)
        if pair in pairs:
            duplicate_pairs += 1
        pairs.add(pair)
    return {
        "directory_rows": len(catalog["rows"]),
        "distinct_urls": len(urls),
        "duplicate_country_url_rows": duplicate_pairs,
        "places": len(places),
        "places_with_rows": sum(by_place[p] > 0 for p in places),
        "directory_record_states": dict(sorted(counts.items())),
        "registry_rows": len(registry),
        "registry_collection_records": dict(Counter(str(r.get("collect", "UNKNOWN")) for r in registry)),
        "registry_reuse_records": dict(Counter(str(r.get("reuse", "UNKNOWN")) for r in registry)),
        "network_scope": "EXPLICIT_PUBLIC_API_PILOT_ONLY",
        "directory_rows_not_automatically_approved_for_collection": len(catalog["rows"]),
    }


def approved_pilot(registry):
    by_id = {r["id"]: r for r in registry}
    out = []
    for source_id, url, key, kind in PILOT:
        r = by_id.get(source_id, {})
        p = urllib.parse.urlsplit(url)
        base = urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, "", ""))
        if (r.get("url") == base and r.get("official") is True
                and r.get("auth") == "none" and r.get("access") == "api"
                and r.get("reuse") == "PASS" and r.get("collect") == "PASS"
                and r.get("login_captcha") not in ("YES", "REQUIRED", "PASS_REQUIRED")
                and safe_url(url)):
            out.append((source_id, url, key, kind))
    return out


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url):
    if url not in {p[1] for p in PILOT} or not safe_url(url):
        raise ValueError("unapproved request")
    host = urllib.parse.urlsplit(url).hostname
    addresses = {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("non-public address")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    req = urllib.request.Request(url, headers={
        "User-Agent": "WMM-GOV-RADAR-SourceHealth/1.0",
        "Accept": "application/json",
        "Accept-Encoding": "identity",
    })
    with opener.open(req, timeout=TIMEOUT) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read(MAX_BYTES + 1)


def previous_row(previous, source_id):
    row = previous.get("sources", {}).get(source_id, {})
    if not isinstance(row, dict):
        raise ValueError("invalid prior source row")
    return row


def probe(spec, previous, now, transport=fetch, sleep=time.sleep):
    source_id, url, key, kind = spec
    old = previous_row(previous, source_id)
    row = {
        "id": source_id, "url": url, "checked_at": stamp(now),
        "attempts": 0, "http": None, "status": "NOT_CHECKED",
        "last_shape_match_at": old.get("last_shape_match_at"),
        "last_good_sha256": old.get("last_good_sha256"),
        "last_good_content_changed_at": old.get("last_good_content_changed_at"),
        "semantic_verified": False, "publication_approved": False,
    }
    # Never issue another request during a previous rate-limit defer interval.
    if old.get("defer_until"):
        until = dt.datetime.fromisoformat(old["defer_until"])
        if now < until:
            row.update(status="RATE_LIMIT_DEFERRED", defer_until=old["defer_until"],
                       checked_at=old.get("checked_at"))
            return row
    for i in range(MAX_ATTEMPTS):
        row["attempts"] += 1
        row["http"] = None
        try:
            code, ctype, body = transport(url)
            row["http"] = code
            if code != 200:
                raise urllib.error.HTTPError(url, code, "", {}, None)
            if len(body) > MAX_BYTES:
                row["status"] = "BODY_LIMIT"
                break
            row["content_type"] = ctype[:120]
            media = ctype.split(";", 1)[0].strip().lower()
            # QA53: these two exact approved WB APIs demonstrably return JSON as text/plain.
            # Do not extend this exception to arbitrary hosts or HTML.
            allowed_media = {"application/json", "text/plain"} if spec in PILOT else {"application/json"}
            if media not in allowed_media:
                row["status"] = "CONTENT_TYPE_MISMATCH"
                break
            data = json.loads(body)
            if not isinstance(data, dict) or not isinstance(data.get(key), kind) or not data[key]:
                row["status"] = "SCHEMA_OR_EMPTY_MISMATCH"
                break
            if kind is list and not all(isinstance(x, dict) for x in data[key]):
                row["status"] = "SCHEMA_OR_EMPTY_MISMATCH"
                break
            if kind is dict and not all(isinstance(x, dict) for x in data[key].values()):
                row["status"] = "SCHEMA_OR_EMPTY_MISMATCH"
                break
            # Fingerprint only the returned record sample, excluding changing API timing metadata.
            digest = hashlib.sha256(json.dumps(data[key], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
            changed = digest != old.get("last_good_sha256")
            row.update(status="API_SHAPE_MATCH", last_shape_match_at=stamp(now),
                       last_good_sha256=digest, sample_count=len(data[key]),
                       sample_changed=changed,
                       last_good_content_changed_at=stamp(now) if changed else old.get("last_good_content_changed_at"))
            break
        except urllib.error.HTTPError as e:
            row["http"] = e.code
            if e.code == 429 or (e.code == 503 and e.headers and e.headers.get("Retry-After")):
                # No immediate retry. If Retry-After is absent/malformed, defer 24 hours.
                from email.utils import parsedate_to_datetime
                until = now + dt.timedelta(days=1)
                h = e.headers.get("Retry-After") if e.headers else None
                if h:
                    try:
                        delay = int(h)
                        if delay >= 0:
                            until = max(until, now + dt.timedelta(seconds=delay))
                    except (ValueError, OverflowError):
                        try:
                            until = max(until, parsedate_to_datetime(h))
                        except (ValueError, TypeError, OverflowError):
                            pass
                row.update(status="RATE_LIMIT_DEFERRED", defer_until=stamp(until))
                break
            if e.code in (401, 403, 451):
                row["status"] = "ACCESS_RESTRICTED"
                break
            if e.code in (404, 410):
                row["status"] = "NOT_FOUND"
                break
            if 300 <= e.code < 400:
                row["status"] = "REDIRECT_REVIEW_REQUIRED"
                break
            row["status"] = "TRANSIENT_HTTP" if e.code in (408, 500, 502, 503, 504) else "HTTP_ERROR"
        except urllib.error.URLError as e:
            if isinstance(e.reason, ssl.SSLCertVerificationError):
                row["status"] = "TLS_VERIFICATION_FAILED"
                break
            row["status"] = "TRANSIENT_NETWORK"
        except ssl.SSLError:
            row["status"] = "TLS_VERIFICATION_FAILED"
            break
        except (TimeoutError, ConnectionError, socket.gaierror):
            row["status"] = "TRANSIENT_NETWORK"
        except (ValueError, TypeError, UnicodeError, RecursionError):
            row["status"] = "INVALID_RESPONSE_OR_POLICY"
            break
        if not row["status"].startswith("TRANSIENT_") or i + 1 == MAX_ATTEMPTS:
            break
        sleep(1)
    return row


def atomic_write(path, obj):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp = f.name
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None and os.path.exists(tmp):
            os.unlink(tmp)


def host_defer_until(rows, url, now):
    """Conservative exact-host cooldown shared across approved endpoints.
    No inference about sibling domains or unrelated providers.
    """
    host = urllib.parse.urlsplit(url).hostname
    deadlines = []
    for row in rows.values():
        if urllib.parse.urlsplit(row["url"]).hostname != host or not row.get("defer_until"):
            continue
        until = dt.datetime.fromisoformat(row["defer_until"])
        if until.tzinfo is None:
            raise ValueError("defer deadline lacks timezone")
        if until > now:
            deadlines.append(until)
    return stamp(max(deadlines)) if deadlines else None


def deferred_row(spec, old, until):
    return {
        "id": spec[0], "url": spec[1], "checked_at": old.get("checked_at"),
        "attempts": 0, "http": None, "status": "RATE_LIMIT_DEFERRED",
        "defer_until": until, "last_shape_match_at": old.get("last_shape_match_at"),
        "last_good_sha256": old.get("last_good_sha256"),
        "last_good_content_changed_at": old.get("last_good_content_changed_at"),
        "semantic_verified": False, "publication_approved": False,
    }


def run(catalog, registry, previous, now, network=False, transport=fetch, sleep=time.sleep):
    inv = inventory(catalog, registry)
    if previous and (previous.get("schema") != SCHEMA or not isinstance(previous.get("sources"), dict)):
        raise ValueError("invalid prior health report")
    approved = approved_pilot(registry)
    sources = {}
    for spec in PILOT:
        source_id = spec[0]
        old = previous_row(previous, source_id)
        if spec not in approved or not network:
            # Preserve evidence dates; never label a skipped run as a fresh success.
            sources[source_id] = {**old, "id": source_id, "url": spec[1],
                                  "status": "POLICY_HOLD" if spec not in approved else "OFFLINE_NOT_CHECKED",
                                  "attempts": 0, "semantic_verified": False, "publication_approved": False}
            sources[source_id].pop("cooldown_origin", None)
            sources[source_id].pop("cooldown_observed_at", None)
        else:
            # Include both prior committed rows and current-run responses. A 429
            # from the first endpoint stops the next endpoint on the same host.
            deadlines = [v for v in (host_defer_until(previous.get("sources", {}), spec[1], now),
                                     host_defer_until(sources, spec[1], now)) if v]
            if deadlines:
                sources[source_id] = deferred_row(spec, old, stamp(max(dt.datetime.fromisoformat(v) for v in deadlines)))
            else:
                sources[source_id] = probe(spec, previous, now, transport, sleep)
    return {"schema": SCHEMA, "generated_at": stamp(now), "inventory": inv,
            "network_enabled": network, "approved_pilot_count": len(approved),
            "sources": sources, "publication_approved": False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--catalog", type=pathlib.Path, default=ROOT / "cf/extra/sources/catalog.json")
    p.add_argument("--registry", type=pathlib.Path, default=ROOT / "tools/sources/registry.json")
    p.add_argument("--output", type=pathlib.Path, required=True)
    p.add_argument("--probe", action="store_true", help="two explicitly approved public API checks only")
    a = p.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))
    previous = load(a.output) if a.output.exists() else {}
    report = run(load(a.catalog), load(a.registry), previous, dt.datetime.now(UTC), network=a.probe)
    atomic_write(a.output, report)
    print(json.dumps({"inventory": report["inventory"], "approved_pilot_count": report["approved_pilot_count"],
                      "source_states": {k: v["status"] for k, v in report["sources"].items()},
                      "publication_approved": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
