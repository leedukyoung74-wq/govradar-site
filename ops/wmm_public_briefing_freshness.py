#!/usr/bin/env python3
"""Read-only GOV RADAR public homepage editorial-briefing freshness audit.
Does not check current news truth, source-feed freshness, login, payments or deploy.
"""
import argparse
import datetime as dt
import html
import json
import re
import urllib.parse
import urllib.request

HOST = "radar.wmm-hoa.com"
LANGUAGES = ("ko", "en", "es", "fr", "ar", "vi", "id")
MAX_BYTES = 1_500_000
BRIEFING = re.compile(
    r"(?i)(?:해설\s*갱신|briefing\s*updated|summary\s*updated|resumen\s*actualizado|mise\s*à\s*jour\s*du\s*résumé)\s*[:：]?\s*(20\d{2}[-./]\d{2}[-./]\d{2})"
)

def check_html(page, today, locale):
    clean = html.unescape(re.sub(r"<[^>]+>", " ", page))
    clean = re.sub(r"\s+", " ", clean)
    dates = []
    for matched in BRIEFING.finditer(clean):
        try:
            dates.append(dt.date.fromisoformat(matched.group(1).replace(".", "-").replace("/", "-")))
        except ValueError:
            pass
    if not dates:
        return {"locale": locale, "result": "UNKNOWN_NO_RECOGNIZED_EDITORIAL_DATE",
                "age_days": None, "needs_human_review": True}
    published = max(dates)
    age = (today - published).days
    status = ("STALE_EDITORIAL_BRIEFING" if age > 2 else
              "RECENT_EDITORIAL_DATE" if age >= 0 else "INVALID_FUTURE_DATE")
    return {"locale": locale, "result": status, "editorial_date": published.isoformat(),
            "age_days": age, "needs_human_review": age > 2 or age < 0}

def fetch_locale(locale, timeout=14):
    if locale not in LANGUAGES:
        raise ValueError("locale not allowlisted")
    url = "https://" + HOST + "/" + locale + "/?stay=1"
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != HOST:
        raise ValueError("host not allowlisted")
    request = urllib.request.Request(
        url, headers={"User-Agent": "WMM-readonly-editorial-date-audit/1.0",
                      "Accept": "text/html"}, method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        redirected = urllib.parse.urlsplit(response.geturl())
        if response.status != 200 or redirected.scheme != "https" or redirected.hostname != HOST:
            raise ValueError("invalid HTTP response or redirect")
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("response too large")
        return data.decode("utf-8", "replace")

def run(today, fetch=fetch_locale):
    checks = []
    for locale in LANGUAGES:
        try:
            checks.append(check_html(fetch(locale), today, locale))
        except (OSError, UnicodeError, ValueError) as error:
            checks.append({"locale": locale, "result": "FETCH_FAILED",
                           "error_type": type(error).__name__, "needs_human_review": True})
    return {"audit_date": today.isoformat(),
            "scope": "PUBLIC_EDITORIAL_BRIEFING_DATE_ONLY",
            "result": "REVIEW_REQUIRED" if any(c["needs_human_review"] for c in checks)
                      else "PASS_EDITORIAL_DATES",
            "locales": checks,
            "claims_not_verified": ["news_accuracy", "collector_freshness",
                                    "customer_permissions", "payments",
                                    "mobile_browser", "published_site_change"],
            "writes": 0, "external_sends": 0, "payments": 0}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=dt.datetime.now(
        dt.timezone(dt.timedelta(hours=9))).date().isoformat())
    args = p.parse_args()
    print(json.dumps(run(dt.date.fromisoformat(args.date)), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
