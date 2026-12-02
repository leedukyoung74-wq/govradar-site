#!/usr/bin/env python3
"""One-shot public NASA EONET source diagnostic. Anonymous GET, read only, no retries."""
import json
import time
import urllib.error
import urllib.request

URL = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&days=10&limit=200"
AGENT = "GOV-RADAR-feed/1.0 (leedukyoung74@gmail.com)"
MAX_BYTES = 1024 * 1024


def check():
    start = time.monotonic()
    request = urllib.request.Request(URL, headers={"User-Agent": AGENT, "Accept": "application/json"})
    out = {"source": "NASA EONET v3", "scope": "single_public_get_no_retry_no_publish", "ok": False}
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = response.read(MAX_BYTES + 1)
            out["http_status"] = response.status
            out["content_type"] = response.headers.get("Content-Type", "").split(";")[0]
            out["bytes_sampled"] = len(data)
            if len(data) > MAX_BYTES:
                out["error"] = "RESPONSE_LIMIT_EXCEEDED"
            else:
                payload = json.loads(data)
                if isinstance(payload, dict) and isinstance(payload.get("events"), list):
                    out["ok"] = response.status == 200
                    out["event_count"] = len(payload["events"])
                else:
                    out["error"] = "INVALID_EVENTS_SCHEMA"
    except urllib.error.HTTPError as error:
        out["http_status"] = error.code
        out["error"] = "HTTPError"
        retry = (error.headers.get("Retry-After", "") if error.headers else "")
        if str(retry).strip().isdecimal():
            out["retry_after_seconds"] = min(int(retry), 86400)
    except (TimeoutError, OSError, ValueError, UnicodeError) as error:
        out["error"] = type(error).__name__
    out["elapsed_s"] = round(time.monotonic() - start, 2)
    return out


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False))
