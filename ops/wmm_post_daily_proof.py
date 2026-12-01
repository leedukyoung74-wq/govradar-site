#!/usr/bin/env python3
"""GOV RADAR: READ-ONLY evidence of daily job and published feeds."""
import datetime as dt
import json,os,sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
UTC=dt.timezone.utc
KST=dt.timezone(dt.timedelta(hours=9))
REPO="leedukyoung74-wq/govradar-site"
RAW="https://raw.githubusercontent.com/"+REPO+"/data/feeds/"
SITE="https://radar.wmm-hoa.com"
FILES=("tenders.json","today.json","cty/_summary.json","awards.json")
PAGES=("/ko/?stay=1","/en/?stay=1")
def stamp(s):
    try:
        v=dt.datetime.fromisoformat(str(s).replace("Z","+00:00"))
        return v.astimezone(UTC) if v.tzinfo else None
    except (ValueError,TypeError,OverflowError):return None
def job(jobs,name):
    states=[j.get("conclusion") for j in jobs if isinstance(j,dict) and
            str(j.get("name") or "").split(" /",1)[0]==name]
    if not states:return "missing"
    if any(x in ("failure","cancelled","timed_out") for x in states):return "failure"
    return "success" if "success" in states else "skipped" if set(states)=={"skipped"} else "unknown"
def verify(source,jobs,feeds,pages,now):
    started=stamp(source.get("started"))
    d={"run_id":source.get("id"),"run_conclusion":source.get("conclusion"),
       "daily_job":job(jobs,"daily"),"source_job":job(jobs,"sources"),
       "html_shells_ok":all(pages.get(p) is True for p in PAGES),"feeds":{},
       "rendered_in_browser_verified":False,"original_notice_truth_verified":False,
       "source_api_calls":0,"customer_posts":0,"data_writes":0}
    def result(name,ok=False):return {**d,"result":name,"ok":ok}
    if started is None or now.tzinfo is None:return result("BLOCKED_CLOCK")
    local=started.astimezone(KST)
    d["slot"]="pm" if local.time()>=dt.time(17) else "am"
    d["started_kst"]=local.isoformat()
    if source.get("conclusion")!="success":return result("FAILED_WORKFLOW_RUN")
    if d["daily_job"]=="failure":return result("FAILED_DAILY_COLLECTOR")
    if d["daily_job"]=="skipped" and d["source_job"]=="success":
        return result("WEEKLY_SOURCE_ONLY_NOT_DAILY",True)
    good=True
    counts={}
    for f in FILES:
        v=feeds.get(f) or {}
        updated=stamp(v.get("updated"))
        kst=updated.astimezone(KST) if updated else None
        count=((v.get("t") or {}).get("n") if f=="cty/_summary.json" else
               (v.get("n") or {}).get("open") if f=="today.json" else v.get("count"))
        age=(now-updated).total_seconds()/3600 if updated else None
        fresh=bool(kst and type(count) is int and count>0 and -0.1<=age<=30
                   and kst.date()==local.date()
                   and (d["slot"]!="pm" or kst.time()>=dt.time(17)))
        if f=="tenders.json":fresh=fresh and isinstance(v.get("items"),list) and len(v["items"])==count
        d["feeds"][f]={"updated":v.get("updated"),"count":count,"fresh_for_slot":bool(fresh)}
        counts[f]=count
        good=good and fresh
    if counts.get("cty/_summary.json")!=counts.get("today.json"):
        good=False;d["country_count_mismatch"]=True
    d["all_feeds_current"]=bool(good)
    if not d["html_shells_ok"]:return result("FAILED_PUBLIC_HTML_FEED_WIRING")
    if not good:return result("FAILED_PUBLISHED_DATA_FOR_SLOT")
    if d["daily_job"]=="skipped":
        return result("COVERED_BY_OTHER_PUBLICATION_DAILY_SKIPPED",True)
    if d["daily_job"]=="success":
        d["this_run_write_attribution_proven"]=False
        return result("PASS_JOB_SUCCESS_AND_PUBLICATION_FRESH",True)
    return result("FAILED_DAILY_JOB_UNVERIFIED")
def get(url,token=""):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in ("api.github.com","raw.githubusercontent.com","radar.wmm-hoa.com") or p.username:
        raise ValueError("blocked_host")
    h={"User-Agent":"WMM-post-daily-GET-only"}
    if p.hostname=="api.github.com":
        if not token:raise ValueError("token_missing")
        h["Authorization"]="Bearer "+token
        h["Accept"]="application/vnd.github+json"
    with urlopen(Request(url,headers=h,method="GET"),timeout=20) as rsp:
        if rsp.status!=200 or urlsplit(rsp.geturl()).hostname!=p.hostname:raise ValueError("http_or_redirect")
        body=rsp.read(2500001)
        if len(body)>2500000:raise ValueError("too_large")
    return body.decode("utf8","replace")
def main():
    try:rid=int(os.environ.get("SOURCE_RUN_ID","0"))
    except ValueError:rid=0
    source={"id":rid,"started":os.environ.get("SOURCE_RUN_STARTED"),"conclusion":os.environ.get("SOURCE_RUN_CONCLUSION")}
    try:
        if rid<=0:raise ValueError("run_id")
        jobs=json.loads(get("https://api.github.com/repos/"+REPO+"/actions/runs/"+str(rid)+"/jobs?per_page=100",
                            os.environ.get("GH_TOKEN",""))).get("jobs")
        if not isinstance(jobs,list):raise ValueError("jobs_missing")
        feeds={f:json.loads(get(RAW+f)) for f in FILES}
        pages={}
        for p in PAGES:
            html=get(SITE+p)
            pages[p]='id="td-open"' in html and '/data/feeds/today.json' in html
        r=verify(source,jobs,feeds,pages,dt.datetime.now(UTC))
    except Exception as exc:
        r={"run_id":rid,"result":"BLOCKED_READBACK","error_type":type(exc).__name__,"ok":False,"data_writes":0}
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/post_daily.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(r,ensure_ascii=False,sort_keys=True))
    return 0 if r["ok"] else 2
if __name__=="__main__":sys.exit(main())
