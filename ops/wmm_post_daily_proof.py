#!/usr/bin/env python3
"""GOV RADAR: READ-ONLY evidence of daily job and published feeds."""
import datetime as dt
import json,os,sys
from pathlib import Path
import re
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
def passed_deadline(item,now):
    """True only after an offset-specific deadline or conservatively at UTC-12 end
    of the publisher's calendar date when the source omits a time zone."""
    raw=str(item.get("deadline_at") or item.get("deadline") or "")
    exact=re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})$",raw)
    if exact:
        when=stamp(raw)
        return now>=when if when is not None else None
    match=re.match(r"^(\d{4}-\d{2}-\d{2})",raw)
    if not match:return None
    try:
        day=dt.date.fromisoformat(match.group(1))
        at=dt.datetime.combine(day,dt.time(23,59,59),
                               tzinfo=dt.timezone(dt.timedelta(hours=-12)))
        return now>=at
    except ValueError:
        return None

def quality_snapshot(feeds,sources,now):
    records=feeds.get("tenders.json",{}).get("items",[])
    if not isinstance(records,list):return {"status":"UNAVAILABLE"}
    grades={};by_source={};expired=0;active=0;unknown=0;stale=0
    for item in records:
        if not isinstance(item,dict):unknown+=1;continue
        grade=str(item.get("verify") or "missing")
        grades[grade]=grades.get(grade,0)+1
        source=str(item.get("source") or "missing")
        by_source[source]=by_source.get(source,0)+1
        if item.get("stale"):stale+=1;continue
        closed=passed_deadline(item,now)
        if closed is None:unknown+=1
        elif closed:expired+=1
        else:active+=1
    states=sources if isinstance(sources,dict) else {}
    dapa=states.get("DAPA (Korea)") or {}
    sam=states.get("SAM.gov (US)") or {}
    # Names are exact: a KONEPS (Korea) source cannot be inferred from the
    # separate archived DAPA sample or from a bare "KONEPS" status key.
    # This is only CACHED search-grade coverage, never API authorization proof.
    koneps=states.get("KONEPS (Korea)") or {}
    last=stamp(koneps.get("last_success")) if isinstance(koneps,dict) else None
    source_current=bool(isinstance(koneps,dict) and
        koneps.get("state") in ("SUCCESS","PARTIAL","EMPTY_SUCCESS") and
        koneps.get("data_freshness")!="HISTORICAL_SAMPLE" and
        last is not None and -dt.timedelta(minutes=5)<=now-last<=dt.timedelta(hours=30))
    candidate_kr=0
    for item in records:
        if not isinstance(item,dict) or item.get("source")!="KONEPS (Korea)" or item.get("stale"):
            continue
        original=urlsplit(str(item.get("url") or ""))
        host=(original.hostname or "").lower()
        if not (original.scheme=="https" and
                host in ("g2b.go.kr","www.g2b.go.kr") and
                not original.username and not original.password and
                original.port in (None,443) and not original.fragment):
            continue
        if passed_deadline(item,now) is False:
            candidate_kr+=1
    return {
      "status":"CACHED_SNAPSHOT_NOT_REALTIME_OFFER_CONFIRMATION",
      "verification_grades":grades,"by_source":by_source,
      "cached_nonstale_total":len(records)-stale,
      "closed_since_publication_or_at_readback":expired,
      "candidate_unexpired_nonstale":active,
      "unknown_deadline_state":unknown,
      "stale_labeled":stale,
      "all_items_individually_verified":False,
      "koneps_source_current":source_current,
      "koneps_current_notice_candidates":candidate_kr if source_current else 0,
      "koneps_current_feed_present":bool(source_current and candidate_kr),
      "koneps_live_api_authorization_verified":False,
      "dapa_state":dapa.get("state","UNKNOWN"),
      "dapa_freshness":dapa.get("data_freshness","UNKNOWN"),
      "dapa_current_notices":dapa.get("kept",0) if dapa.get("data_freshness")!="HISTORICAL_SAMPLE" else 0,
      "sam_coverage":sam.get("coverage","UNKNOWN"),
      "sam_partial":sam.get("coverage_partial",True),
      "site_can_show_snapshot_as_current_without_refresh":expired>0,
    }

def verify(source,jobs,feeds,pages,now,sources=None):
    started=stamp(source.get("started"))
    d={"run_id":source.get("id"),"run_conclusion":source.get("conclusion"),
       "daily_job":job(jobs,"daily"),"source_job":job(jobs,"sources"),
       "html_shells_ok":all(pages.get(p) is True for p in PAGES),"feeds":{},
       "rendered_in_browser_verified":False,"original_notice_truth_verified":False,
       "source_api_calls":0,"customer_posts":0,"data_writes":0}
    d["public_feed_quality"]=quality_snapshot(feeds,sources,now)
    def result(name,ok=False):return {**d,"result":name,"ok":ok}
    if started is None or now.tzinfo is None:return result("BLOCKED_CLOCK")
    local=started.astimezone(KST)
    d["slot"]="pm" if local.time()>=dt.time(17) else "am"
    d["started_kst"]=local.isoformat()
    # Inspect independent public-feed freshness even when the upstream workflow
    # failed after publishing. A red provider gate must remain red, but must
    # not erase valid readback evidence or imply no data was published.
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
    d["public_feed_snapshot_fresh_for_slot"]=bool(good)
    d["source_run_write_attribution_proven"]=False
    if source.get("conclusion")!="success":return result("FAILED_WORKFLOW_RUN")
    if d["daily_job"]=="failure":return result("FAILED_DAILY_COLLECTOR")
    # A weekly source-only outcome can be green only if the entire upstream
    # workflow succeeded. Keep the failed-run guard ahead of this exception.
    if d["daily_job"]=="skipped" and d["source_job"]=="success":
        return result("WEEKLY_SOURCE_ONLY_NOT_DAILY",True)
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
        sources=json.loads(get(RAW+"sources_status.json"))
        pages={}
        for p in PAGES:
            html=get(SITE+p)
            pages[p]='id="td-open"' in html and '/data/feeds/today.json' in html
        r=verify(source,jobs,feeds,pages,dt.datetime.now(UTC),sources=sources)
    except Exception as exc:
        r={"run_id":rid,"result":"BLOCKED_READBACK","error_type":type(exc).__name__,"ok":False,"data_writes":0}
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/post_daily.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(r,ensure_ascii=False,sort_keys=True))
    return 0 if r["ok"] else 2
if __name__=="__main__":sys.exit(main())
