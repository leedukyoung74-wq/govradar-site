#!/usr/bin/env python3
"""Public read-only GOV RADAR release evidence. Never reads credentials or modifies production.
Run only in a review workflow. HTTP GET against public URLs, bounded bytes per response.
"""
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

BASE = "https://radar.wmm-hoa.com"
LOCALES = ("ko", "en", "es", "fr", "ar", "vi", "id")
FONTS = (
    "NEXONLv1GothicOTFLight.woff",
    "NEXONLv1GothicOTF.woff",
    "NEXONLv1GothicOTFBold.woff",
)
TARGETS = (
    [(f"/{lang}/", "html", 4096) for lang in LOCALES]
    + [("/assets/site.css", "css", 65536)]
    + [(f"/assets/fonts/{name}", "font", 4096) for name in FONTS]
    + [("/data/todo.json", "json", 2097152)]
)


def probe(path, kind, limit):
    url = BASE + path
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": "WMM-GOVRADAR-Public-QA/1.0 (+read-only)",
            "Accept": "*/*",
        },
    )
    result = {"path": path, "kind": kind, "ok": False}
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            status = response.status
            content_type = response.headers.get("Content-Type", "").split(";")[0].lower().strip()
            content_length = response.headers.get("Content-Length")
            payload = response.read(limit + 1)
            overflow = len(payload) > limit
            result.update(
                http_status=status,
                content_type=content_type,
                sampled_bytes=min(len(payload), limit),
                sample_sha256=hashlib.sha256(payload[:limit]).hexdigest()[:16],
                content_length=content_length,
                last_modified=response.headers.get("Last-Modified"),
            )
            valid = status == 200
            if kind == "html":
                valid &= content_type in ("text/html", "application/xhtml+xml")
                valid &= b"<html" in payload[:limit].lower() or b"<!doctype" in payload[:limit].lower()
            elif kind == "css":
                valid &= content_type in ("text/css", "text/plain", "application/octet-stream")
                valid &= b"WMM Nexon" in payload[:limit]
            elif kind == "font":
                valid &= payload.startswith((b"wOFF", b"wOF2"))
                valid &= (content_length is None or int(content_length) > 1024)
                valid &= len(payload) > 1024
            elif kind == "json":
                valid &= not overflow
                if valid:
                    try:
                        doc = json.loads(payload)
                        valid &= isinstance(doc, (list, dict))
                    except (ValueError, UnicodeDecodeError):
                        valid = False
            result["ok"] = bool(valid)
            if not valid:
                result["error"] = "TYPE_CONTENT_OR_SIZE_CHECK_FAILED"
    except urllib.error.HTTPError as exc:
        result.update(http_status=exc.code, error="HTTP_ERROR")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        result.update(error=type(exc).__name__)
    return result


def main():
    rows = [probe(*spec) for spec in TARGETS]
    ok = sum(r["ok"] for r in rows)
    output = {
        "status": "PASS" if ok == len(rows) else "FAIL",
        "scope": "public_get_only_no_publish_no_auth",
        "site": BASE,
        "passed": ok,
        "checked": len(rows),
        "results": rows,
        "limits": [
            "HTTP 200 and content checks do not prove browser render or business correctness",
            "This checks current production, not the unmerged candidate",
        ],
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fp:
            fp.write(f"### GOV RADAR public readback: {ok}/{len(rows)} PASS\n")
            fp.write("| URL | Status | HTTP | Type |\n|---|---|---|---|\n")
            for r in rows:
                fp.write(f"| \`{r['path']}\` | {'PASS' if r['ok'] else 'FAIL'} | {r.get('http_status', '-')} | {r.get('content_type', '-')} |\n")
            fp.write("\nThis test is read-only; it does not prove deployed candidate or browser layout.\n")
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
