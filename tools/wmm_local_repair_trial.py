"""Opt-in local AI repair trial on a fixed synthetic fixture only.

No customer code, filesystem writes, generated-code execution, queue or deploy.
"""
import json
import time
from datetime import datetime, timezone
from urllib.request import Request, build_opener, ProxyHandler
from wmm_ollama_inventory import inventory, NoRedirect, require_metadata
from wmm_candidate_inspection import inspect_candidate, digest

MODEL = "qwen2.5-coder:1.5b"
URL = "http://127.0.0.1:11434/api/generate"
PATH = "tools/wmm_trial_fixture.py"
BASELINE = "def add(a, b):\n    return a - b\n"
TASK = "Fix add(a, b) so it returns the sum. Preserve the function name and arguments."
PROMPT = ("Return a JSON object with exactly one key candidate containing the complete corrected Python source. "
          "No commands or Markdown. Task: " + TASK + "\nSource:\n" + BASELINE)
MAX_RESPONSE = 32768

def local_generate():
    require_metadata(MODEL)
    body=json.dumps({"model":MODEL,"prompt":PROMPT,"format":"json","stream":False,
                     "keep_alive":0,"options":{"temperature":0,"num_predict":256,"num_ctx":2048}}).encode()
    req=Request(URL,data=body,headers={"Content-Type":"application/json","Accept":"application/json"})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=120) as response:
        if response.status!=200:
            raise ValueError("unexpected HTTP status")
        raw=response.read(MAX_RESPONSE+1)
    if len(raw)>MAX_RESPONSE:
        raise ValueError("response too large")
    return json.loads(raw)

def _models(reader):
    return {row["id"]:row["model_digest"] for row in reader(datetime.now(timezone.utc))["models"]}

def _parse(response):
    if (not isinstance(response,dict) or response.get("done") is not True
            or response.get("model")!=MODEL or response.get("error") is not None):
        raise ValueError("invalid generation response")
    raw=response.get("response")
    if not isinstance(raw,str) or len(raw.encode("utf-8"))>MAX_RESPONSE:
        raise ValueError("invalid candidate response")
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key]=value
        return out
    parsed=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(parsed,dict) or set(parsed)!={"candidate"} or not isinstance(parsed["candidate"],str):
        raise ValueError("invalid candidate contract")
    return parsed["candidate"]

def trial(*, reader=inventory, generator=local_generate):
    """One trial. Callbacks can be mocked; receipts are not authenticated evidence."""
    start_models=_models(reader)
    base={"model":MODEL,"fixture_only":True,"commercial_approved":False,"native_queue_attached":False,
          "apply_authorized":False,"tests_executed":False,
          "independent_review_verified":False,"benchmark_verified":False,
          "evidence_authenticated":False,"production_deployed":False}
    if MODEL not in start_models:
        return {**base,"status":"HOLD_MODEL_NOT_LISTED","generation_returned":False}
    started=time.monotonic()
    response=generator()
    elapsed=round((time.monotonic()-started)*1000)
    candidate=_parse(response)
    if _models(reader).get(MODEL)!=start_models[MODEL]:
        return {**base,"status":"HOLD_MODEL_CHANGED","generation_returned":True}
    inspection=inspect_candidate(PATH,BASELINE,candidate,allowed_paths=[PATH],
                                 expected_baseline_sha256=digest(BASELINE))
    return {**base,"status":inspection["status"],"generation_returned":True,
            "model_digest":start_models[MODEL],"elapsed_ms":elapsed,
            "baseline":BASELINE,"candidate":candidate,"inspection":inspection}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-local-fixture-trial",action="store_true",required=True)
    p.parse_args()
    try:
        result=trial()
        print(json.dumps(result,ensure_ascii=False))
        raise SystemExit(0 if result["status"]=="STATIC_CANDIDATE_INSPECTED" else 2)
    except (OSError,ValueError,SyntaxError,KeyError,TypeError) as exc:
        print(json.dumps({"status":"HOLD_LOCAL_TRIAL_ERROR","error_type":type(exc).__name__,
                          "apply_authorized":False,"tests_executed":False}))
        raise SystemExit(2)
