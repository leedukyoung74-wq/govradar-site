"""Offline-only KONEPS procurement response contract. Does NOT call a provider.

This is not an activated data pipeline. A later separately reviewed collector
must supply authorized API credentials and actual provider responses. Source:
https://www.data.go.kr/data/15129394/openapi.do
The official November 2026 catalog update limits one query to <=7 days.
"""
import datetime as dt
import json
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

KST = dt.timezone(dt.timedelta(hours=9))
SOURCE = "KONEPS (Korea)"
# The already-reviewed, owner-only main branch probe names the works API
# operation "works"; the customer-facing category remains "construction".
CATEGORIES = {"goods", "services", "construction", "works", "foreign"}
WITHDRAWN = ("취소", "철회", "중단", "cancelled", "withdrawn")
MAX_PAGE = 1000

MAX_QUERY_DAYS = 7   # Inclusive calendar-date window per official 2026-11-10 change.
MAX_QUERY_WINDOWS = 5  # Review-only fail-closed budget; no API calls.

def plan_query_windows(start, end, category, *, max_windows=MAX_QUERY_WINDOWS):
    """Return <=7-day inclusive KST calendar windows, without making requests.

    A real future collector must independently cap pages and HTTP requests
    and verify the authorized operation name for each business category.
    This function deliberately produces no URL and accepts no API key.
    """
    if category not in CATEGORIES:
        raise ValueError("category_not_allowlisted")
    if not isinstance(start, str) or not isinstance(end, str):
        raise ValueError("dates_not_iso_strings")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", end):
        raise ValueError("dates_not_iso_day")
    try:
        first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    except ValueError as exc:
        raise ValueError("invalid_calendar_date") from exc
    if last < first:
        raise ValueError("reversed_date_window")
    if type(max_windows) is not int or not (1 <= max_windows <= MAX_QUERY_WINDOWS):
        raise ValueError("request_window_budget_invalid")
    windows = []
    current = first
    while current <= last:
        if len(windows) >= max_windows:
            raise ValueError("request_window_budget_exceeded")
        finish = min(current + dt.timedelta(days=MAX_QUERY_DAYS - 1), last)
        windows.append({"category": category,
                        "from_kst": current.strftime("%Y%m%d") + "0000",
                        "to_kst": finish.strftime("%Y%m%d") + "2359",
                        "days_inclusive": (finish - current).days + 1})
        current = finish + dt.timedelta(days=1)
    return windows


def _positive_int(value, name, *, zero_ok=False):
    if isinstance(value, bool):
        raise ValueError(name + "_not_integer")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(name + "_not_integer") from exc
    if str(value).strip() != str(number) and not (isinstance(value, str) and value.isdigit()):
        raise ValueError(name + "_not_integer")
    if number < (0 if zero_ok else 1):
        raise ValueError(name + "_out_of_bounds")
    return number


def _deadline(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("deadline_missing")
    raw = value.strip()
    if re.fullmatch(r"\d{12}", raw):
        parsed = dt.datetime.strptime(raw, "%Y%m%d%H%M")
    elif re.fullmatch(r"\d{14}", raw):
        parsed = dt.datetime.strptime(raw, "%Y%m%d%H%M%S")
    else:
        try:
            parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("deadline_invalid") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST)


def _official_url(value):
    if not isinstance(value, str):
        return ""
    u = urlsplit(value.strip())
    host = (u.hostname or "").lower()
    if u.scheme.lower() != "https" or not (host == "g2b.go.kr" or host.endswith(".g2b.go.kr")):
        return ""
    try:
        port = u.port
    except ValueError:
        return ""
    if (u.username or u.password or port not in (None, 443) or u.fragment
            or not u.path or u.path == "/"):
        return ""
    return value.strip()


def normalize_notice(item, category, *, now=None):
    """A structurally valid notice is still only a SEARCH-grade candidate."""
    if category not in CATEGORIES or not isinstance(item, dict):
        raise ValueError("invalid_category_or_record")
    notice_no = str(item.get("bidNtceNo") or "").strip()
    rev = str(item.get("bidNtceOrd") or "00").strip()
    if not notice_no or not re.fullmatch(r"[0-9A-Za-z-]{5,35}", notice_no):
        raise ValueError("notice_id_invalid")
    if not re.fullmatch(r"[0-9A-Za-z-]{1,8}", rev):
        raise ValueError("notice_revision_invalid")
    title = str(item.get("bidNtceNm") or "").strip()
    buyer = str(item.get("dminsttNm") or item.get("ntceInsttNm") or "").strip()
    if not title or not buyer:
        raise ValueError("title_or_buyer_missing")
    url = _official_url(item.get("bidNtceDtlUrl"))
    if not url:
        raise ValueError("official_detail_url_invalid")
    for field in ("bidNtceSttusNm", "ntceKindNm"):
        status = str(item.get(field) or "").lower()
        if any(flag in status for flag in WITHDRAWN):
            return None
    end = _deadline(item.get("bidClseDt"))
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now_timezone_missing")
    if end <= now.astimezone(KST):
        return None
    return {"iso": "KR", "title": title[:220], "buyer": buyer[:160],
            "deadline": end.date().isoformat(), "deadline_at": end.isoformat(timespec="seconds"),
            "url": url, "sid": notice_no + ":" + rev, "source": SOURCE,
            "type": "construction" if category == "works" else category,
            "verify": "search", "stale": False}


def parse_page(payload, category, *, now=None):
    """Normalize a single API page; never claim complete national coverage."""
    if category not in CATEGORIES or not isinstance(payload, dict):
        raise ValueError("response_or_category_invalid")
    response = payload.get("response")
    if not isinstance(response, dict):
        raise ValueError("response_missing")
    header = response.get("header")
    # Main's bounded KONEPS probe already accepts these three documented/
    # observed success tokens. Keep the same narrow allowlist; never treat a
    # bare HTTP 200 or nonzero gateway error as a successful provider response.
    if not isinstance(header, dict) or str(header.get("resultCode")) not in ("00", "0", "NORMAL_SERVICE"):
        raise ValueError("provider_result_not_success")
    body = response.get("body")
    if not isinstance(body, dict):
        raise ValueError("response_body_missing")
    total = _positive_int(body.get("totalCount"), "totalCount", zero_ok=True)
    page = _positive_int(body.get("pageNo", 1), "pageNo")
    limit = _positive_int(body.get("numOfRows", 100), "numOfRows")
    if page > MAX_PAGE or limit > 1000:
        raise ValueError("unbounded_provider_pagination")
    entries = body.get("items")
    if isinstance(entries, dict):
        entries = entries.get("item")
    if entries is None:
        entries = []
    if isinstance(entries, dict):
        entries = [entries]
    if not isinstance(entries, list) or any(not isinstance(x, dict) for x in entries):
        raise ValueError("provider_items_invalid")
    if len(entries) > limit:
        raise ValueError("provider_page_exceeds_limit")
    if total > 0 and not entries:
        raise ValueError("nonempty_total_but_empty_page")
    if total == 0 and entries:
        raise ValueError("zero_total_but_records_present")
    normalized, rejected, skipped, seen = [], 0, 0, set()
    for item in entries:
        try:
            record = normalize_notice(item, category, now=now)
        except ValueError:
            rejected += 1
            continue
        if record is None:
            skipped += 1
            continue
        if record["sid"] in seen:
            skipped += 1
            continue
        seen.add(record["sid"])
        normalized.append(record)
    return {"rows": normalized,
            "status": "PARTIAL",  # one bounded page != confirmed whole KONEPS
            "coverage": "BOUNDED_QUERY_NOT_ALL_KOREA",
            "provider_total": total, "page_no": page, "page_size": limit,
            "raw": len(entries), "rejected": rejected, "skipped": skipped,
            "verified_live_api": False}


# Offline parser only: XML may be returned despite a JSON request or by a
# provider gateway. Reject XML gateway errors, DTD/entities, oversized bodies
# and unknown envelopes. No HTTP, credential, source status or publication.
MAX_RESPONSE_BYTES = 450000

def parse_document(raw, category, *, now=None):
    """Parse an authorized provider's JSON OR narrow XML envelope offline."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("response_too_large")
        try:
            doc = raw.decode("utf-8")
        except UnicodeError as exc:
            raise ValueError("response_encoding_invalid") from exc
    elif isinstance(raw, str):
        if len(raw.encode("utf-8")) > MAX_RESPONSE_BYTES:
            raise ValueError("response_too_large")
        doc = raw
    else:
        raise ValueError("response_not_text")
    doc = doc.lstrip("\ufeff \n\r\t")
    if not doc:
        raise ValueError("response_empty")
    if not doc.startswith("<"):
        try:
            data = json.loads(doc)
        except (ValueError, TypeError) as exc:
            raise ValueError("provider_json_invalid") from exc
        return parse_page(data, category, now=now)
    if "<!DOCTYPE" in doc.upper() or "<!ENTITY" in doc.upper():
        raise ValueError("xml_unsafe_declaration")
    try:
        root = ET.fromstring(doc)
    except ET.ParseError as exc:
        raise ValueError("provider_xml_invalid") from exc
    local = lambda el: str(el.tag).rsplit("}",1)[-1]
    if local(root) != "response":
        raise ValueError("provider_xml_gateway_not_data")
    def children(el, tag):
        return [x for x in el if local(x) == tag]
    headers = children(root,"header")
    bodies = children(root,"body")
    if len(headers) != 1 or len(bodies) != 1:
        raise ValueError("provider_xml_envelope_invalid")
    def single_text(el, name, default=None):
        m = children(el,name)
        if len(m) > 1:
            raise ValueError("provider_xml_duplicate_field")
        if not m:
            return default
        return (m[0].text or "").strip()
    code = single_text(headers[0], "resultCode")
    body = bodies[0]
    nests = children(body,"items")
    if len(nests) > 1:
        raise ValueError("provider_xml_multiple_items")
    rows = []
    if nests:
        for record in children(nests[0],"item"):
            # Duplicate official fields are ambiguous and cannot be normalized.
            fields = [local(node) for node in record]
            if len(fields) != len(set(fields)):
                raise ValueError("provider_xml_duplicate_field")
            rows.append({local(node): (node.text or "").strip() for node in record})
    data = {"response": {"header": {"resultCode": code},
            "body": {"totalCount": single_text(body,"totalCount"),
                     "pageNo": single_text(body,"pageNo",1),
                     "numOfRows": single_text(body,"numOfRows",100),
                     "items": {"item":rows}}}}
    return parse_page(data, category, now=now)
