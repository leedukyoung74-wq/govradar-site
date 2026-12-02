"""Separate World Bank deadline uncertainty from confirmed-open tender listings.

The World Bank states that submission times follow the country and tender
document. Its public search feed may omit the local UTC offset. For a notice
whose local calendar deadline is already before the reporting day in Korea,
a source-search hit alone is NOT proof that applications remain open.

Do not delete the source notice, invent a timezone, or turn a search hit into
a verified submission window. This filter is intentionally conservative.
"""
import datetime as dt
import re

# Valid ISO local date, or date plus clock with NO offset. Explicit Z or +HH:MM
# is deliberately excluded: those records can be assessed with exact UTC time.
LOCAL_WITHOUT_ZONE = re.compile(
    r"^(\d{4}-\d{2}-\d{2})(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?)?$"
)
REASON = "WB_BORROWER_LOCAL_DEADLINE_WITHOUT_OFFSET_PAST_KST_DATE"


def needs_deadline_review(notice, reporting_date):
    """True only for World Bank local-clock notices older than the KST date."""
    if not isinstance(notice, dict) or notice.get("source") != "World Bank":
        return False
    if isinstance(reporting_date, dt.datetime):
        reporting_date = reporting_date.date()
    if not isinstance(reporting_date, dt.date):
        return False
    raw = str(notice.get("deadline_at") or notice.get("deadline") or "").strip()
    match = LOCAL_WITHOUT_ZONE.fullmatch(raw)
    if match is None:
        return False
    try:
        deadline = dt.date.fromisoformat(match.group(1))
    except ValueError:
        return False  # Invalid deadlines have their own upstream rejection.
    return deadline < reporting_date


def split_deadline_review(notices, reporting_date):
    """Keep uncertain records in a separate evidence list, out of open counts."""
    eligible, review = [], []
    for notice in notices:
        if needs_deadline_review(notice, reporting_date):
            uncertain = dict(notice)
            uncertain["deadline_zone_unverified"] = True
            uncertain["deadline_review_reason"] = REASON
            uncertain["open_status"] = "LOCAL_DEADLINE_REVIEW"
            uncertain["urgent"] = False
            # Preserve verify/search provenance and existing stale metadata.
            # A new search can still be real even if application is not open.
            review.append(uncertain)
        else:
            eligible.append(notice)
    return eligible, review
