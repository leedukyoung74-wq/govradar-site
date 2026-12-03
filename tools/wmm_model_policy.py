"""Offline WMM model selection policy. Never runs models or creates a queue."""
from datetime import datetime, timedelta, timezone
import re

WEIGHTS = {"success":25,"accuracy":20,"quality":15,"review":15,
           "free":10,"speed":5,"security":5,"recovery":5}
ROLES = frozenset(("task_planner","frontend","backend","database","api",
                   "debugger","patch_author","security_reviewer","test_author",
                   "independent_reviewer","release_gate","recovery"))
MIN_SAMPLES = 5
MAX_AGE = timedelta(hours=72)
MAX_CANDIDATES = 50
MAX_ATTEMPTS = 3
# Known research-only variants; not an exhaustive license database.
COMMERCIAL_HOLD_IDS=frozenset(("qwen2.5:3b","qwen2.5-coder:3b",
    "qwen/qwen2.5-3b-instruct","qwen/qwen2.5-coder-3b-instruct",
    "qwen/qwen2.5-3b","qwen/qwen2.5-coder-3b"))

def _time(value):
    if not isinstance(value, str):
        raise ValueError("invalid timestamp")
    dt = datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt

def _score(metrics):
    if not isinstance(metrics, dict) or set(metrics) != set(WEIGHTS):
        raise ValueError("missing metrics")
    if any(type(v) is not int or not 0 <= v <= 100 for v in metrics.values()):
        raise ValueError("invalid metric")
    return sum(metrics[k]*w for k,w in WEIGHTS.items())

def rank_candidates(records, role, now, *, attempted=(), exclude_families=()):
    """Return advisory rankings from externally verified evidence, no execution.

    Caller owns authenticity of inventory, scores, cost and timestamps.
    Discovery is not verification. No benchmark data means no automatic selection.
    """
    if role not in ROLES or not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError("invalid role or clock")
    if not isinstance(records, list) or len(records)>5000:
        raise ValueError("invalid inventory")
    seen, accepted, rejected = set(), [], []
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("invalid candidate")
        mid = row.get("id")
        if not isinstance(mid,str) or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,160}",mid):
            raise ValueError("invalid model id")
        if mid in seen:
            raise ValueError("duplicate model id")
        seen.add(mid)
        reason = None
        try:
            family = row.get("family")
            roles = row.get("roles")
            if not isinstance(family,str) or not family.strip():
                raise ValueError("family required")
            if not isinstance(roles,list) or any(not isinstance(x,str) or x not in ROLES for x in roles):
                raise ValueError("invalid roles")
            if mid.casefold() in COMMERCIAL_HOLD_IDS:
                reason = "KNOWN_RESEARCH_LICENSE_HOLD"
            elif role not in roles:
                reason = "ROLE_MISMATCH"
            elif mid in attempted or family in exclude_families:
                reason = "EXCLUDED"
            elif row.get("verified") is not True or row.get("available") is not True:
                reason = "UNVERIFIED_OR_UNAVAILABLE"
            elif row.get("license_ok") is not True or row.get("security_ok") is not True:
                reason = "LICENSE_OR_SECURITY_HOLD"
            elif type(row.get("cost_microusd")) is not int or row["cost_microusd"] != 0:
                reason = "COST_HOLD"
            elif type(row.get("samples")) is not int or row["samples"] < MIN_SAMPLES:
                reason = "INSUFFICIENT_EVIDENCE"
            elif not timedelta(0) <= now-_time(row.get("verified_at")) <= MAX_AGE:
                reason = "STALE_OR_FUTURE_EVIDENCE"
            else:
                score = _score(row.get("metrics"))
                if score < 8000:
                    reason = "BELOW_AUTO_THRESHOLD"
                else:
                    accepted.append({"id":mid,"family":family,"score_basis_points":score})
        except (ValueError, TypeError, OverflowError):
            reason = "MALFORMED_EVIDENCE"
        if reason:
            rejected.append({"id":mid,"reason":reason})
    accepted.sort(key=lambda x:(-x["score_basis_points"],x["id"]))
    return {"ranked":accepted[:MAX_CANDIDATES],"rejected":rejected,
            "eligible_count":len(accepted),"execution_requested":False}

def next_candidate(records, role, now, *, attempted=(), exclude_families=()):
    """Fail closed after three attempts; never start another worker."""
    if not isinstance(attempted,(list,tuple)) or any(not isinstance(x,str) for x in attempted):
        raise ValueError("invalid attempts")
    if len(set(attempted)) != len(attempted):
        raise ValueError("duplicate attempts")
    result = rank_candidates(records,role,now,attempted=attempted,exclude_families=exclude_families)
    if len(attempted)>=MAX_ATTEMPTS:
        return {"status":"HOLD_RETRY_LIMIT","candidate":None,"execution_requested":False}
    return {"status":"ADVISORY_SELECTION" if result["ranked"] else "HOLD_NO_ELIGIBLE_MODEL",
            "candidate":next(iter(result["ranked"]),None),"execution_requested":False}
