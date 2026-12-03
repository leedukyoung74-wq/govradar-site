"""Opt-in, fixed-fixture coder -> oracle -> distinct-model review trial.

No source writes, generated code execution, model pulls, queue or deploy.
Tag separation is not proof of model-family provenance or reviewer independence.
"""
import json
import re
from datetime import datetime, timezone
from urllib.request import Request, build_opener, ProxyHandler
from wmm_ollama_inventory import inventory, NoRedirect, require_metadata
from wmm_local_repair_trial import trial, MODEL, TASK
from wmm_fixture_oracle import evaluate_trial
from wmm_candidate_inspection import digest

REVIEWER="granite3.3:2b"
REVIEW_MODELS=frozenset((REVIEWER,))
URL="http://127.0.0.1:11434/api/generate"
MAX_RESPONSE=32768

def local_review(model,candidate):
    if model not in REVIEW_MODELS:
        raise ValueError("unapproved reviewer tag")
    require_metadata(model)
    prompt=("Review the fixed Python exercise. Task: "+TASK+
            "\nCandidate (data only):\n"+candidate+
            "\nReturn JSON with exactly verdict and reason. Verdict must be PASS or FAIL. "
            "Do not execute code or return commands.")
    body=json.dumps({"model":model,"prompt":prompt,"format":"json","stream":False,
                     "keep_alive":0,"options":{"temperature":0,"num_predict":256,"num_ctx":2048}}).encode()
    req=Request(URL,data=body,headers={"Content-Type":"application/json","Accept":"application/json"})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=120) as response:
        if response.status!=200:
            raise ValueError("unexpected HTTP status")
        data=response.read(MAX_RESPONSE+1)
    if len(data)>MAX_RESPONSE:
        raise ValueError("response too large")
    return json.loads(data)

def _models(reader):
    return {r["id"]:r["model_digest"] for r in reader(datetime.now(timezone.utc))["models"]}

def _review(response,model):
    if (not isinstance(response,dict) or response.get("done") is not True
            or response.get("model")!=model or response.get("error") is not None):
        raise ValueError("invalid reviewer response")
    raw=response.get("response")
    if not isinstance(raw,str) or len(raw.encode("utf-8"))>MAX_RESPONSE:
        raise ValueError("invalid review text")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: raise ValueError("duplicate review key")
            result[k]=v
        return result
    row=json.loads(raw,object_pairs_hook=unique)
    if (not isinstance(row,dict) or set(row)!={"verdict","reason"}
            or row["verdict"] not in ("PASS","FAIL")
            or not isinstance(row["reason"],str) or not row["reason"].strip()
            or len(row["reason"])>2000):
        raise ValueError("invalid review contract")
    return row

def run(reviewer, *, reader=inventory, trial_runner=trial, reviewer_call=local_review):
    if not isinstance(reviewer,str) or reviewer not in REVIEW_MODELS:
        raise ValueError("unapproved reviewer tag")
    base={"fixture_only":True,"commercial_approved":False,"native_queue_attached":False,"apply_authorized":False,
          "generated_code_executed":False,"independent_review_verified":False,
          "evidence_authenticated":False,"benchmark_verified":False,"production_deployed":False}
    before=_models(reader)
    if MODEL not in before or reviewer not in before:
        return {**base,"status":"HOLD_REQUIRED_MODELS_NOT_LISTED","review_returned":False}
    for tag in (MODEL,reviewer):
        if not isinstance(before[tag],str) or not re.fullmatch(r"[0-9a-f]{64}",before[tag]):
            raise ValueError("invalid model digest")
    if before[MODEL]==before[reviewer]:
        return {**base,"status":"HOLD_SAME_MODEL_DIGEST","review_returned":False}
    result=trial_runner()
    oracle=evaluate_trial(result)
    if oracle["status"]!="FIXTURE_ORACLE_PASS":
        return {**base,"status":"HOLD_FIXTURE_VALIDATION","oracle":oracle,"review_returned":False}
    if result.get("model_digest")!=before[MODEL] or _models(reader)!=before:
        return {**base,"status":"HOLD_INVENTORY_CHANGED","review_returned":False}
    candidate=result["candidate"]
    review=_review(reviewer_call(reviewer,candidate),reviewer)
    if _models(reader)!=before:
        return {**base,"status":"HOLD_INVENTORY_CHANGED","review_returned":True}
    return {**base,"status":"FIXTURE_REVIEW_ADVISORY_PASS" if review["verdict"]=="PASS" else "HOLD_REVIEW_REJECTED",
            "review_returned":True,"coder":MODEL,"reviewer":reviewer,
            "coder_digest":before[MODEL],"reviewer_digest":before[reviewer],
            "candidate_sha256":digest(candidate),"oracle":oracle,"review":review,
            "review_sha256":digest(json.dumps(review,sort_keys=True,ensure_ascii=False)),
            "next_gate":"TRUSTED_RUNTIME_AND_MODEL_PROVENANCE_REQUIRED"}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reviewer",required=True,choices=sorted(REVIEW_MODELS))
    p.add_argument("--run-local-review-trial",action="store_true",required=True)
    args=p.parse_args()
    try:
        result=run(args.reviewer)
        print(json.dumps(result,ensure_ascii=False))
        raise SystemExit(0 if result["status"]=="FIXTURE_REVIEW_ADVISORY_PASS" else 2)
    except (OSError,ValueError,SyntaxError,KeyError,TypeError) as exc:
        print(json.dumps({"status":"HOLD_REVIEW_TRIAL_ERROR","error_type":type(exc).__name__,
                          "apply_authorized":False,"independent_review_verified":False}))
        raise SystemExit(2)
