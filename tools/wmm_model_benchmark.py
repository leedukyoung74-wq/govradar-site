"""Offline benchmark aggregation. Inputs require trusted external readback.

No signature verification, model calls, persistence, queue or execution here.
"""
from datetime import datetime, timedelta
import re
from wmm_model_policy import ROLES, WEIGHTS, MIN_SAMPLES, rank_candidates

MAX_AGE = timedelta(hours=72)
SHA = re.compile(r"[0-9a-f]{64}")
IDENT = re.compile(r"[A-Za-z0-9_.:/-]{1,160}")

def _id(value):
    if not isinstance(value,str) or not IDENT.fullmatch(value):
        raise ValueError("invalid identifier")
    return value

def _sha(value):
    if not isinstance(value,str) or not SHA.fullmatch(value):
        raise ValueError("invalid evidence hash")
    return value

def _time(value, now):
    if not isinstance(value,str):
        raise ValueError("invalid timestamp")
    t=datetime.fromisoformat(value.replace("Z","+00:00"))
    if t.tzinfo is None or not timedelta(0)<=now-t<=MAX_AGE:
        raise ValueError("stale or future evidence")
    return t

def aggregate_benchmark(model, role, samples, now):
    """Create an advisory ranking record from distinct reviewed task evidence.

    Caller must authenticate all inputs from real runtime and independent tests.
    Hash formats and timestamps alone cannot establish authenticity.
    """
    if role not in ROLES or not isinstance(now,datetime) or now.tzinfo is None:
        raise ValueError("invalid role or clock")
    if not isinstance(model,dict) or not isinstance(samples,list) or not MIN_SAMPLES<=len(samples)<=1000:
        raise ValueError("insufficient or invalid samples")
    mid=_id(model.get("id"))
    family=_id(model.get("family"))
    digest=_sha(model.get("model_digest"))
    verified_at=_time(model.get("verified_at"),now)
    for flag in ("verified","available","license_ok","security_ok"):
        if model.get(flag) is not True:
            raise ValueError("model prerequisite missing")
    if type(model.get("cost_microusd")) is not int or model["cost_microusd"]!=0:
        raise ValueError("unknown or paid model")
    tasks, runs, outputs, sums=set(),set(),set(),dict.fromkeys(WEIGHTS,0)
    oldest=verified_at
    for sample in samples:
        if not isinstance(sample,dict) or sample.get("model_id")!=mid or sample.get("role")!=role or sample.get("model_digest")!=digest:
            raise ValueError("sample identity mismatch")
        task=_id(sample.get("task_id"))
        run=_id(sample.get("run_id"))
        output=_sha(sample.get("result_sha256"))
        _sha(sample.get("test_log_sha256"))
        _sha(sample.get("review_log_sha256"))
        if task in tasks or run in runs or output in outputs:
            raise ValueError("duplicate benchmark evidence")
        tasks.add(task); runs.add(run); outputs.add(output)
        if _id(sample.get("reviewer_family"))==family or _id(sample.get("reviewer_id"))==mid:
            raise ValueError("non-independent reviewer")
        if sample.get("actual_call") is not True or sample.get("review_completed") is not True:
            raise ValueError("missing call or review evidence")
        if type(sample.get("cost_microusd")) is not int or sample["cost_microusd"]!=0:
            raise ValueError("sample cost not zero")
        oldest=min(oldest,_time(sample.get("completed_at"),now))
        metrics=sample.get("metrics")
        if not isinstance(metrics,dict) or set(metrics)!=set(WEIGHTS):
            raise ValueError("missing metrics")
        for key,value in metrics.items():
            if type(value) is not int or not 0<=value<=100:
                raise ValueError("invalid metric")
            sums[key]+=value
        if metrics["free"]!=100 or metrics["success"] not in (0,100):
            raise ValueError("inconsistent cost or success metric")
    return {"id":mid,"family":family,"roles":[role],"model_digest":digest,
            "verified":True,"available":True,"license_ok":True,"security_ok":True,
            "cost_microusd":0,"samples":len(samples),"verified_at":oldest.isoformat(),
            "metrics":{key:value//len(samples) for key,value in sums.items()},
            "evidence_status":"STRUCTURE_ONLY_EXTERNAL_AUTHENTICATION_REQUIRED",
            "execution_requested":False}

def advisory_rank(verified_inputs, role, now):
    """Rank externally authenticated bundles; malformed bundles fail closed."""
    if not isinstance(verified_inputs,list) or len(verified_inputs)>5000:
        raise ValueError("invalid bundles")
    rows=[aggregate_benchmark(b["model"],role,b["samples"],now) for b in verified_inputs]
    return rank_candidates(rows,role,now)
