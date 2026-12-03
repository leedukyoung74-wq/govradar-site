"""Opt-in local-only Ollama smoke probe; no pulls, shell, scheduler or coding."""
import hashlib
import json
import time
from datetime import datetime, timezone
from urllib.request import Request, build_opener, ProxyHandler
from wmm_ollama_inventory import inventory, NoRedirect, require_metadata
from wmm_local_repair_trial import MODEL

URL="http://127.0.0.1:11434/api/generate"
# Restrict probes to explicitly approved local model tags, not cloud aliases.
APPROVED_MODELS=frozenset((MODEL,))
PROMPT="Return exactly the text WMM_LOCAL_READY and nothing else."
EXPECTED="WMM_LOCAL_READY"
MAX_BYTES=128_000

def generate_local(model):
    if model not in APPROVED_MODELS:
        raise ValueError("model not approved for local smoke probe")
    require_metadata(model)
    body=json.dumps({"model":model,"prompt":PROMPT,"stream":False,
                     "keep_alive":0,"options":{"temperature":0,"num_predict":32,"num_ctx":1024}}).encode()
    req=Request(URL,data=body,headers={"Content-Type":"application/json","Accept":"application/json"})
    opener=build_opener(ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=90) as response:
        if response.status!=200:
            raise ValueError("unexpected HTTP status")
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("response too large")
    return json.loads(raw)

def probe(model, *, inventory_reader=inventory, generator=generate_local):
    if not isinstance(model,str) or model not in APPROVED_MODELS:
        raise ValueError("model not approved for local smoke probe")
    now=datetime.now(timezone.utc)
    before=inventory_reader(now)
    listed={x["id"]:x for x in before["models"]}
    if model not in listed:
        return {"status":"HOLD_MODEL_NOT_LISTED","model":model,"actual_call":False,
                "benchmark_verified":False,"execution_requested":False}
    digest=listed[model]["model_digest"]
    start=time.monotonic()
    response=generator(model)
    elapsed=round((time.monotonic()-start)*1000)
    if not isinstance(response,dict):
        raise ValueError("invalid response")
    answer=response.get("response")
    if (response.get("done") is not True or response.get("model")!=model
            or not isinstance(answer,str) or len(answer)>4096
            or response.get("error") is not None):
        raise ValueError("invalid generation evidence")
    # Recheck tag digest to catch replacement during the probe.
    after=inventory_reader(datetime.now(timezone.utc))
    current={x["id"]:x["model_digest"] for x in after["models"]}
    passed=answer.strip()==EXPECTED and current.get(model)==digest
    return {"status":"LOCAL_SMOKE_PASS" if passed else "HOLD_LOCAL_SMOKE_MISMATCH",
            "model":model,"model_digest":digest,"actual_call":True,
            "observed_at":datetime.now(timezone.utc).isoformat(),
            "response_sha256":hashlib.sha256(answer.encode()).hexdigest(),
            "elapsed_ms":elapsed,"benchmark_verified":False,
            "execution_requested":False,"work_order_executed":False}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--model",choices=sorted(APPROVED_MODELS),required=True)
    p.add_argument("--run-local-probe",action="store_true",required=True)
    args=p.parse_args()
    try:
        out=probe(args.model)
        print(json.dumps(out))
        raise SystemExit(0 if out["status"]=="LOCAL_SMOKE_PASS" else 2)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(json.dumps({"status":"HOLD_LOCAL_PROBE_ERROR","error_type":type(exc).__name__,
                          "benchmark_verified":False}))
        raise SystemExit(2)
