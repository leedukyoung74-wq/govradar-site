#!/usr/bin/env python3
"""Read-only BM3/R6 cyber status contract check. No auth probe, no writes."""
import json
import sys
from datetime import datetime, timezone
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler

URL = "https://radar.wmm-hoa.com/api/cyberlive?status=1"
ORIGIN = "http://127.0.0.1:8765"
COUNTS = ("rw", "kev", "cert", "csaf", "c2")
CERTS = ("KISA", "JPCERT/CC", "CERT-FR", "NCSC")
ABUSE_STATES = {"BLOCKED_TERMS", "CONFIG_REQUIRED", "UNVERIFIED", "OK",
                "AUTH_FAILED", "RATE_LIMITED", "UPSTREAM_ERROR"}
MAX_BODY = 64000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def age_minutes(value, now):
    if not isinstance(value, str):
        raise ValueError("missing timestamp")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("timezone missing")
    age = (now - stamp).total_seconds() / 60
    if age < -2:
        raise ValueError("future timestamp")
    return round(age, 1)


def evaluate(payload, cors, now=None):
    """Return sanitized transport/contract and health separately."""
    now = now or datetime.now(timezone.utc)
    if cors not in ("*", ORIGIN):
        raise ValueError("CORS_NOT_ALLOWED")
    if not isinstance(payload, dict):
        raise ValueError("NOT_OBJECT")
    if set(payload) - {"at", "sources", "counts", "csaf_at", "abusech"}:
        raise ValueError("UNEXPECTED_FIELDS")
    sources, counts, abuse = (payload[k] for k in ("sources", "counts", "abusech"))
    if not all(isinstance(x, dict) for x in (sources, counts, abuse)):
        raise ValueError("INVALID_SCHEMA")
    if set(counts) != set(COUNTS) or any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("INVALID_COUNTS")
    if set(sources) != set(COUNTS) | {"abusech"}:
        raise ValueError("INVALID_SOURCE_KEYS")
    if set(abuse) - {"state", "key_ok", "http", "probe"}:
        raise ValueError("UNEXPECTED_ABUSE_FIELDS")
    if abuse.get("state") not in ABUSE_STATES or type(abuse.get("key_ok")) is not bool:
        raise ValueError("INVALID_ABUSE_STATE")
    if abuse["state"] != sources["abusech"] or abuse["key_ok"] != (abuse["state"] == "OK"):
        raise ValueError("INCONSISTENT_ABUSE_STATE")
    issues = []
    at_age = age_minutes(payload.get("at"), now)
    if at_age > 20:
        issues.append("STATUS_CACHE_STALE")
    for key in ("rw", "kev", "csaf", "c2"):
        if type(sources[key]) is not bool:
            raise ValueError("INVALID_SOURCE_FLAG")
        if not sources[key]:
            issues.append(key.upper() + "_FAILED")
    cert = sources["cert"]
    if cert is False:
        issues.append("CERT_FAILED")
    elif isinstance(cert, dict) and set(cert) == set(CERTS) and all(type(x) is bool for x in cert.values()):
        issues.extend("CERT_" + name + "_FAILED" for name in CERTS if not cert[name])
    else:
        raise ValueError("INVALID_CERT_FLAGS")
    csaf_age = None
    if sources["csaf"]:
        csaf_age = age_minutes(payload.get("csaf_at"), now)
        if csaf_age > 120:
            issues.append("CSAF_CACHE_STALE")
        if counts["csaf"] == 0:
            issues.append("CSAF_EMPTY_UNVERIFIED")
    if abuse.get("probe") != "NO_PUBLIC_PROBE":
        issues.append("NO_PUBLIC_PROBE_NOT_CONFIRMED")
    if abuse["state"] != "BLOCKED_TERMS":
        issues.append("ABUSECH_" + abuse["state"])
    return {"transport": "PASS", "health": "DEGRADED" if issues else "PASS",
            "status_age_minutes": at_age, "csaf_age_minutes": csaf_age,
            "counts": counts, "abusech_state": abuse["state"], "issues": issues,
            "scope": "status/cache age only; not individual source freshness or local app installation"}


def check():
    try:
        req = Request(URL, headers={"Origin": ORIGIN, "Accept": "application/json",
                                   "User-Agent": "WMM-BM3-R6-status-readonly/1.0"})
        with build_opener(NoRedirect()).open(req, timeout=25) as response:
            if response.status != 200:
                raise ValueError("HTTP_NOT_200")
            if response.headers.get_content_type() != "application/json":
                raise ValueError("NOT_JSON")
            body = response.read(MAX_BODY + 1)
            if len(body) > MAX_BODY:
                raise ValueError("BODY_TOO_LARGE")
            return evaluate(json.loads(body), response.headers.get("Access-Control-Allow-Origin"))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return {"transport": "FAIL", "health": "UNKNOWN", "error_type": type(exc).__name__}


if __name__ == "__main__":
    result = check()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["health"] == "PASS" else 1)
