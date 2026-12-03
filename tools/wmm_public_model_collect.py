"""Read-only public Hugging Face discovery. No inference or model download."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from wmm_model_discovery import build_ledger

ROOT="https://huggingface.co/api/models"
TASKS=("text-generation","text2text-generation","translation","summarization",
       "text-to-image","image-to-text","automatic-speech-recognition",
       "text-to-speech","feature-extraction","text-classification")
MAX_BYTES=2_000_000
MODEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,78}/[A-Za-z0-9][A-Za-z0-9_.-]{0,78}")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def fetch_public(url):
    req=Request(url,headers={"Accept":"application/json","User-Agent":"WMM-PublicDiscovery/1"})
    with build_opener(NoRedirect()).open(req,timeout=15) as response:
        if response.status!=200:
            raise ValueError("unexpected HTTP status")
        data=response.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("response exceeds limit")
    return json.loads(data)

def collect(task, now, *, limit=50, fetch=fetch_public):
    """One bounded request. Caller owns scheduling and storage."""
    if task not in TASKS or type(limit) is not int or not 1<=limit<=100:
        raise ValueError("invalid task or limit")
    if not isinstance(now,datetime) or now.tzinfo is None:
        raise ValueError("invalid clock")
    url=ROOT+"?"+urlencode({"pipeline_tag":task,"sort":"downloads","direction":-1,"limit":limit})
    data=fetch(url)
    if not isinstance(data,list) or not data or len(data)>limit:
        raise ValueError("empty or invalid response")
    records=[]; skipped=0
    for item in data:
        if not isinstance(item,dict):
            skipped+=1; continue
        mid=item.get("id")
        if (not isinstance(mid,str) or not MODEL.fullmatch(mid)
                or item.get("private") is not False or item.get("gated") not in (None,False)
                or item.get("disabled") is True or item.get("pipeline_tag")!=task):
            skipped+=1; continue
        records.append({"id":mid,"provider":"huggingface","source_url":"https://huggingface.co/"+mid,
                        "discovered_at":now.isoformat()})
    ledger=build_ledger(records,now)
    return {"status":"DISCOVERY_ONLY" if records else "HOLD_NO_ELIGIBLE_METADATA",
            "task":task,"source":url,"received":len(data),"skipped":skipped,
            "ledger":ledger,"execution_requested":False}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--task",choices=TASKS,required=True)
    p.add_argument("--limit",type=int,default=50)
    a=p.parse_args()
    try:
        result=collect(a.task,datetime.now(timezone.utc),limit=a.limit)
        print(json.dumps(result,ensure_ascii=False))
        raise SystemExit(0 if result["status"]=="DISCOVERY_ONLY" else 2)
    except (OSError,ValueError) as exc:
        print(json.dumps({"status":"HOLD_SOURCE_ERROR","error_type":type(exc).__name__}))
        raise SystemExit(2)
