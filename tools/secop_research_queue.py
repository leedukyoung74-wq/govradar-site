"""Bounded SECOP API research queue, isolated from production tender feeds.
The government API is reachable; original notice validation may be unavailable.
Never convert a floating clock to a production deadline or count as open.
"""
import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import urllib.request
import urllib.error
from urllib.parse import urlencode
import secop_review as S

DATASET="https://www.datos.gov.co/d/p6dx-8zbt/visualization"
BASE="https://www.datos.gov.co/resource/p6dx-8zbt.json"
LIMIT=50
MAX_BYTES=2*1024*1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def query(now):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("aware clock required")
    local=now.astimezone(dt.timezone(dt.timedelta(hours=-5))).date()
    start=local.isoformat()+"T00:00:00"
    end=(local+dt.timedelta(days=14)).isoformat()+"T00:00:00"
    k=S.API_FIELDS
    where=(k["status"]+" = 'Publicado' AND "+k["opening"]+" = 'Abierto' AND "+
           k["awarded"]+" = 'No' AND "+k["phase"]+" = 'Presentación de oferta' AND "+
           k["deadline_at"]+" >= '"+start+"' AND "+k["deadline_at"]+" < '"+end+"'")
    return BASE+"?"+urlencode({"$select":",".join(k.values()),"$where":where,
               "$order":k["deadline_at"]+" ASC,"+k["process_id"]+" ASC","$limit":LIMIT})

def fetch(now):
    req=urllib.request.Request(query(now),headers={"User-Agent":"WMM-GOV-RADAR-public-evidence/1.0","Accept":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as r:
        if r.status!=200 or r.headers.get_content_type()!="application/json":
            raise ValueError("unexpected response")
        body=r.read(MAX_BYTES+1)
        if len(body)>MAX_BYTES:
            raise ValueError("response size exceeded")
        return json.loads(body)

def build_snapshot(rows,now):
    if not isinstance(rows,list) or len(rows)>LIMIT or any(not isinstance(x,dict) for x in rows):
        raise ValueError("invalid bounded sample")
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("aware clock required")
    review=S.review_api_rows(rows,now)
    queue=[]
    for r in review["records"]:
        if r.get("reason")=="api_clock_requires_original_notice_match":
            queue.append({"process_id":r["process_id"],"notice_url":r["tentative_notice_url"],
                          "source_timestamp_interpretation_unverified":r["tentative_deadline_at"],
                          "status":"CLOCK_AND_ORIGINAL_UNVERIFIED",
                          "production_import":False,"open_verified":False})
        elif r["decision"]=="REVIEW_CANDIDATE":
            queue.append({"process_id":r["process_id"],"notice_url":r["notice_url"],
                          "source_timestamp_explicit":r["deadline_at"],
                          "status":"ORIGINAL_STATUS_UNVERIFIED",
                          "production_import":False,"open_verified":False})
    return {"schema":"wmm.secop_research_queue.v1","checked_at":now.isoformat(),
            "source":DATASET,"sample_limit":LIMIT,"input_rows":len(rows),
            "sample_cap_reached":len(rows)==LIMIT,"invalid_identity_rows":review["invalid_identity_rows"],
            "decision_counts":dict(Counter(r.get("reason",r["decision"]) for r in review["records"])),
            "review_only":True,"production_import":False,"open_verified":False,
            "coverage_complete":False,"review_queue":queue}

def write_snapshot(report,output):
    p=Path(output).resolve()
    if set(x.lower() for x in p.parts)&{"dist","public","data_branch","feeds","live","cf"}:
        raise ValueError("production output path prohibited")
    if p.name!="secop-research-queue.json":
        raise ValueError("dedicated review filename required")
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x",encoding="utf8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
        f.write("\n")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",required=True)
    a=ap.parse_args()
    now=dt.datetime.now(dt.timezone.utc)
    try:
        report=build_snapshot(fetch(now),now)
        write_snapshot(report,a.output)
    except (OSError,ValueError,TypeError) as e:
        # Avoid printing source data or URLs from exceptions.
        print(json.dumps({"result":"REVIEW_FETCH_OR_WRITE_FAILED","error_type":type(e).__name__}))
        raise SystemExit(1)
    print(json.dumps({"result":"REVIEW_SNAPSHOT_WRITTEN","input_rows":report["input_rows"],
        "review_queue_count":len(report["review_queue"]),"decision_counts":report["decision_counts"],
        "sample_cap_reached":report["sample_cap_reached"],"production_import":False,
        "open_verified":False},sort_keys=True))

if __name__=="__main__":
    main()
