"""World Bank record policy shared by search and official recheck.

Observed active notice classes are intentionally allowlisted. A new notice
type is held for review, not inferred open. Published does not mean open.
"""
import datetime as dt
import re

OP = re.compile(r"OP[0-9]{8,12}", re.ASCII)
OPEN_TYPES = {"invitation for bids", "request for expression of interest",
              "invitation for prequalification"}

def text(value):
    return " ".join(value.casefold().split()) if isinstance(value,str) else ""

def kind(value):
    v=text(value)
    if any(w in v for w in ("cancel", "withdraw", "annul")):
        return "CANCELLED"
    if "award" in v:
        return "AWARD"
    if v in OPEN_TYPES:
        return "SOLICITATION"
    if "plan" in v or "general procurement notice" in v:
        return "PLAN"
    return "UNKNOWN"

def date_only(value):
    if not isinstance(value,str):
        return None
    # Official field is date or ISO timestamp. Reject malformed suffixes.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?",value):
        return None
    try:
        d=dt.date.fromisoformat(value[:10])
        if len(value)>10:
            dt.datetime.fromisoformat(value.replace("Z","+00:00"))
        return d.isoformat()
    except ValueError:
        return None

def exact_record(obj, sid):
    if not isinstance(sid,str) or not OP.fullmatch(sid) or not isinstance(obj,dict):
        return None
    rows=obj.get("procnotices")
    if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows):
        return None
    matches=[r for r in rows if r.get("id")==sid]
    return matches[0] if len(matches)==1 else None

def check(row):
    """Record classification, not an assertion that a solicitation remains open."""
    k=kind(row.get("notice_type"))
    status=text(row.get("notice_status"))
    deadline=date_only(row.get("submission_deadline_date"))
    if not isinstance(row.get("id"),str) or not OP.fullmatch(row["id"]):
        reason="invalid-notice-id"
    elif k=="CANCELLED" or status in {"cancelled","canceled","withdrawn","cancellation"}:
        reason="cancelled-notice"
    elif k=="AWARD":
        reason="award-notice"
    elif k!="SOLICITATION":
        reason="non-solicitation-or-unknown"
    elif status!="published":
        reason="not-published"
    elif text(row.get("procurement_method_code"))=="indv":
        reason="individual-consultant"
    elif deadline is None:
        reason="no-deadline"
    else:
        reason=""
    return {"kind":k,"deadline":deadline,"reason":reason,
            "deadline_required":k=="SOLICITATION",
            "deadline_policy":"NOT_REQUIRED_FOR_AWARD" if k=="AWARD" else "REQUIRED_FOR_SOLICITATION" if k=="SOLICITATION" else "NOT_OPEN_ELIGIBLE"}
