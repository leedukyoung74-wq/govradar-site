"""Read-only local Ollama inventory. Never pulls, generates or executes models."""
import json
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
             "observed_at":now.isoformat(),"status":"LISTED_NOT_EXECUTION_VERIFIED",
             "verified":False,"available":False,"license_ok":False,"security_ok":False,
             "cost_microusd":None,"samples":0,"execution_requested":False}
        if name in rows and rows[name]!=row:
            raise ValueError("conflicting model inventory")
        rows[name]=row
    return {"status":"INVENTORY_ONLY" if rows else "HOLD_NO_LOCAL_MODELS",
            "models":[rows[k] for k in sorted(rows)],"listed_count":len(rows),
            "execution_verified_count":0,"execution_requested":False}

if __name__=="__main__":
    try:
        out=inventory(datetime.now(timezone.utc))
        print(json.dumps(out,ensure_ascii=False))
        raise SystemExit(0 if out["listed_count"] else 2)
    except (OSError,ValueError) as exc:
        print(json.dumps({"status":"HOLD_LOCAL_INVENTORY_ERROR","error_type":type(exc).__name__}))
        raise SystemExit(2)
