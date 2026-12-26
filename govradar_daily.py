"""Collect public GOV RADAR feed metadata for private review."""

import concurrent.futures
import datetime as dt
import email.utils
import http.client
import json
import pathlib
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


# Publisher ownership is curated. A distinct owner is not corroboration.
SOURCES = (
    ("government", "GOV.UK announcements", "uk-government", "https://www.gov.uk/search/news-and-communications.atom", "feed"),
    ("media", "BBC World", "bbc", "https://feeds.bbci.co.uk/news/world/rss.xml", "feed"),
    ("environment", "NOAA general news", "us-noaa", "https://www.noaa.gov/rss.xml", "feed"),
    ("weather", "US National Weather Service", "us-noaa", "https://api.weather.gov/alerts/active.atom", "feed"),
    ("emergency", "Global Disaster Alert and Coordination System", "gdacs", "https://www.gdacs.org/xml/rss.xml", "feed"),
    ("public_defence", "UK Ministry of Defence public information", "uk-government", "https://www.gov.uk/government/organisations/ministry-of-defence", "availability"),
)
KST = dt.timezone(dt.timedelta(hours=9))
MAX_BYTES = 8_000_000
ATTEMPTS = 3
RETRY_SECONDS = 5
MAX_RETRY_AFTER_SECONDS = 60  # A server asking for longer is left to the next run.


def temporary(result):
    """Network trouble, HTTP 429 or 5xx. A 4xx or an unreadable feed is a real fault and is not retried."""
    return bool(result.get("network_error")) or (
        result["status"] == "http_error" and (result["http_status"] == 429 or result["http_status"] >= 500))


def retry_after_seconds(value):
    """Seconds asked for by a Retry-After header (delay or HTTP date); None if absent or invalid."""
    value = (value or "").strip()
    if re.fullmatch(r"[0-9]+", value):
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt.timezone.utc)
        return max(0.0, (when - dt.datetime.now(dt.timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def collect(source):
    for attempt in range(1, ATTEMPTS + 1):
        result = dict(collect_once(source), attempts=attempt)
        if not temporary(result) or attempt == ATTEMPTS:
            return result
        asked = retry_after_seconds(result.get("retry_after")) or 0
        if asked > MAX_RETRY_AFTER_SECONDS:
            return result
        time.sleep(max(RETRY_SECONDS, asked))


def collect_once(source):
    category, publisher, owner, url, mode = source
    result = dict(category=category, publisher=publisher, owner=owner, url=url)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "WMM-GOV-RADAR/1.0 (internal feed review)"})
        with urllib.request.urlopen(request, timeout=15) as response:
            result.update(http_status=response.status, final_url=response.url)
            if mode == "availability":
                return dict(result, status="availability_only", items=[])
            payload = response.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            raise ValueError("feed exceeds size limit")
        if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
            raise ValueError("feed includes unsupported XML declarations")
        root = ET.fromstring(payload)
        kind = root.tag.split("}")[-1]
        if kind not in {"rss", "feed"}:
            raise ValueError("unsupported feed format")
        entries = root.findall("./channel/item") if kind == "rss" else root.findall("{*}entry")
        items = {}
        for entry in entries:
            link = next((element.get("href") or element.text or ""
                         for element in entry.findall("{*}link")
                         if element.get("rel", "alternate") == "alternate"), "").strip()
            parsed = urllib.parse.urlsplit(link)
            if owner == "gdacs" and parsed.scheme == "http" and parsed.netloc.lower() == "www.gdacs.org":
                parsed = parsed._replace(scheme="https")
            if parsed.scheme != "https" or not parsed.hostname or parsed.username:
                continue
            key = urllib.parse.urlunsplit(parsed._replace(fragment=""))
            items[key] = {
                "url": key,
                "title": (entry.findtext("{*}title") or "").strip()[:300],
                "published": (entry.findtext("{*}published") or entry.findtext("{*}pubDate")
                              or entry.findtext("{*}updated") or "").strip()[:100],
            }
        return dict(result, status="no_usable_links" if entries and not items else "ok",
                    items=list(items.values()), feed_entry_count=len(entries),
                    duplicate_or_rejected=len(entries) - len(items))
    except urllib.error.HTTPError as error:
        return dict(result, status="http_error", http_status=error.code,
                    retry_after=error.headers.get("Retry-After"), items=[])
    except (OSError, http.client.HTTPException, ValueError, ET.ParseError) as error:
        return dict(result, status="failed", error=str(error), items=[],
                    network_error=isinstance(error, (OSError, http.client.IncompleteRead)))


def main():
    now = dt.datetime.now(KST)
    directory = pathlib.Path(__file__).resolve().parent / "govradar-reports"
    directory.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        sources = list(pool.map(collect, SOURCES))
    owners = {}
    for source in sources:
        if source["status"] == "ok" and source["items"]:
            owners.setdefault(source["category"], set()).add(source["owner"])
    report = {
        "run_at_kst": now.isoformat(),
        "sources": sources,
        "owners_with_items_by_category": {category: sorted(group) for category, group in owners.items()},
        "independence": "Publisher ownership grouping only. Claim-level corroboration requires review.",
        "claude_qa": "pending",
        "scope": "Limited pilot. Public defence release page availability only. Internal review.",
    }
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as temp:
        json.dump(report, temp, ensure_ascii=False, indent=2)
    pathlib.Path(temp.name).replace(directory / (now.strftime("%Y-%m-%d_%H%M%S_%f") + ".json"))
    for source in sources:
        print(source["publisher"], "|", source["status"], "| HTTP", source.get("http_status", "-"), "| items",
              len(source["items"]), "| attempts", source["attempts"], "|", source.get("error", ""))
    return int(any(source["status"] not in {"ok", "availability_only"} for source in sources))


if __name__ == "__main__":
    raise SystemExit(main())
