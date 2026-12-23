#!/usr/bin/env python3
"""Anonymous, read-only GOV RADAR request-API health sentinel. No form writes."""
import json
import time
import urllib.error
import urllib.request

URL = "https://radar.wmm-hoa.com/api/req"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check():
    start = time.monotonic()
    req = urllib.request.Request(URL, method="GET", headers={
        "User-Agent": "WMM-GOVRADAR-ReadOnly-QA/1.0",
        "Accept": "application/json",
    })
    out = {"probe": "anonymous_GET_/api/req", "scope": "read_only_no_credentials", "result": "UNKNOWN"}
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=12) as response:
            out["http_status"] = response.status
            out["content_type"] = response.headers.get("Content-Type", "").split(";")[0]
    except urllib.error.HTTPError as exc:
        out["http_status"] = exc.code
    except (TimeoutError, OSError) as exc:
        out["error"] = type(exc).__name__
    status = out.get("http_status")
    if status in (401, 403):
        out["result"] = "AUTH_GUARD_PRESENT"
    elif status == 503:
        out["result"] = "SERVICE_UNAVAILABLE"
    elif status == 404:
        out["result"] = "ROUTE_MISSING_OR_NOT_ROUTED"
    elif status == 200:
        out["result"] = "UNEXPECTED_UNAUTHENTICATED_200_CHECK_FOR_DATA_EXPOSURE"
    elif status in (301, 302, 303, 307, 308):
        out["result"] = "REDIRECT_REQUIRES_MANUAL_REVIEW"
    elif status is not None:
        out["result"] = "HTTP_" + str(status)
    out["elapsed_s"] = round(time.monotonic() - start, 2)
    return out


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False))
