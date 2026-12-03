"""Read-only local Ollama inventory. Never pulls, generates or executes models."""
import json
import hashlib
import re
from datetime import datetime, timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

URL="http://127.0.0.1:11434/api/tags"
MAX_BYTES=2_000_000
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def fetch_tags():
    opener=build_opener(ProxyHandler({}),NoRedirect())
    with opener.open(Request(URL,headers={"Accept":"application/json"}),timeout=5) as response:
        if response.status!=200:
            raise ValueError("unexpected HTTP status")
        data=response.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("response too large")
    return json.loads(data)

def inventory(now, *, fetch=fetch_tags):
    if not isinstance(now,datetime) or now.tzinfo is None:
        raise ValueError("invalid clock")
    data=fetch()
    if not isinstance(data,dict) or not isinstance(data.get("models"),list) or len(data["models"])>5000:
        raise ValueError("invalid inventory")
    rows={}
    for item in data["models"]:
        if not isinstance(item,dict):
            raise ValueError("invalid model entry")
        name=item.get("name")
        digest=item.get("digest")
        size=item.get("size")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}",name):
            raise ValueError("invalid model name")
        if not isinstance(digest,str) or not re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}",digest):
            raise ValueError("invalid model digest")
        if type(size) is not int or size<=0:
            raise ValueError("invalid size")
        row={"id":name,"model_digest":digest.removeprefix("sha256:"),"size_bytes":size,
             "remote_indicated":any(item.get(k) not in (None,"") for k in ("remote_model","remote_host")),
             "observed_at":now.isoformat(),"status":"LISTED_NOT_EXECUTION_VERIFIED",
             "verified":False,"available":False,"license_ok":False,"security_ok":False,
             "cost_microusd":None,"samples":0,"execution_requested":False}
        if name in rows and rows[name]!=row:
            raise ValueError("conflicting model inventory")
        rows[name]=row
    return {"status":"INVENTORY_ONLY" if rows else "HOLD_NO_LOCAL_MODELS",
            "models":[rows[k] for k in sorted(rows)],"listed_count":len(rows),
            "execution_verified_count":0,"execution_requested":False}

# These are evaluation hints, not a verified publisher digest allowlist.
EVALUATION_FAMILIES={"qwen2.5-coder:1.5b":"qwen2","granite3.3:2b":"granite"}
SHOW_URL="http://127.0.0.1:11434/api/show"

def fetch_show(model):
    if model not in EVALUATION_FAMILIES:
        raise ValueError("unknown evaluation model")
    req=Request(SHOW_URL,data=json.dumps({"model":model,"verbose":False}).encode(),
                headers={"Content-Type":"application/json","Accept":"application/json"})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=5) as response:
        if response.status!=200:
            raise ValueError("unexpected metadata status")
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("metadata exceeds limit")
    return json.loads(raw)

def require_metadata(model, *, reader=inventory, show=fetch_show):
    """Fail closed on mismatched metadata before a real generation request.
    Daemon-reported fields are not cryptographic evidence or proof of offline operation.
    """
    if model not in EVALUATION_FAMILIES:
        raise ValueError("unknown evaluation model")
    def current():
        rows=reader(datetime.now(timezone.utc))["models"]
        matches=[row for row in rows if row["id"]==model]
        if len(matches)!=1 or matches[0].get("remote_indicated") is not False:
            raise ValueError("local metadata unavailable or remote indicated")
        h=matches[0].get("model_digest")
        if not isinstance(h,str) or not re.fullmatch(r"[0-9a-f]{64}",h):
            raise ValueError("invalid model digest")
        return h
    before=current()
    data=show(model)
    if not isinstance(data,dict) or data.get("error") is not None:
        raise ValueError("invalid model metadata")
    if any(data.get(k) not in (None,"") for k in ("remote_model","remote_host")):
        raise ValueError("remote metadata indicated")
    details=data.get("details")
    if (not isinstance(details,dict) or details.get("family")!=EVALUATION_FAMILIES[model]
            or details.get("format")!="gguf"):
        raise ValueError("unexpected model family or format")
    license_text=data.get("license")
    if not isinstance(license_text,str) or not 1000<=len(license_text)<=100000:
        raise ValueError("missing license text")
    normalized=" ".join(license_text.casefold().split())
    if ("apache license version 2.0, january 2004" not in normalized
            or "terms and conditions for use" not in normalized
            or "qwen research license" in normalized or "non-commercial" in normalized
            or "noncommercial" in normalized):
        raise ValueError("license text does not match evaluation policy")
    if current()!=before:
        raise ValueError("model changed during metadata check")
    return {"model":model,"model_digest":before,"family":details["family"],
            "license_text_sha256":hashlib.sha256(license_text.encode("utf-8")).hexdigest(),
            "status":"METADATA_SCREENED_ONLY","provenance_verified":False,
            "offline_verified":False,"commercial_approved":False}

if __name__=="__main__":
    try:
        out=inventory(datetime.now(timezone.utc))
        print(json.dumps(out,ensure_ascii=False))
        raise SystemExit(0 if out["listed_count"] else 2)
    except (OSError,ValueError) as exc:
        print(json.dumps({"status":"HOLD_LOCAL_INVENTORY_ERROR","error_type":type(exc).__name__}))
        raise SystemExit(2)
