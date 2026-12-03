"""Read-only FDIC failed-bank list adapter. No forecasts, publication or scheduling."""
import csv
import datetime as dt
import io
import json
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

URL="https://www.fdic.gov/bank-failures/download-data.csv"
PUBLIC_LIST="https://www.fdic.gov/bank-failures/failed-bank-list"
MAX_BYTES=4_000_000
FIELDS=("Bank Name","City","State","Cert","Acquiring Institution","Closing Date","Fund")
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**k):
        return None

def fetch():
    req=Request(URL,headers={"User-Agent":"WMM-FinancialRadar/1","Accept":"text/csv"})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=20) as resp:
        if resp.status!=200:
            raise ValueError("unexpected response status")
        raw=resp.read(MAX_BYTES+1)
    return raw

def parse(raw, now):
    if not isinstance(now,dt.datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("aware clock required")
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BYTES:
        raise ValueError("invalid response size")
    try:
        txt=raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        txt=raw.decode("cp1252")
    rows=csv.DictReader(io.StringIO(txt),strict=True)
    headers=rows.fieldnames or []
    clean=[x.strip() for x in headers]
    if len(set(clean))!=len(clean) or not set(FIELDS)<=set(clean):
        raise ValueError("unexpected FDIC headers")
    rows.fieldnames=clean
    out={}
    for row in rows:
        if None in row or any(not isinstance(row.get(k),str) for k in FIELDS):
            raise ValueError("malformed FDIC row")
        name,cert,closing,fund=(row[k].strip() for k in ("Bank Name","Cert","Closing Date","Fund"))
        if not name or len(name)>300 or not re.fullmatch(r"\d{1,10}",cert) or not re.fullmatch(r"\d{1,10}",fund):
            raise ValueError("invalid bank identity")
        day=None
        for fmt in ("%d-%b-%y","%d-%b-%Y","%m/%d/%Y","%B %d, %Y","%Y-%m-%d"):
            try:
                day=dt.datetime.strptime(closing,fmt).date()
                break
            except ValueError:
                continue
        if day is None or not dt.date(1934,1,1)<=day<=now.date():
            raise ValueError("invalid closure date")
        state=row["State"].strip()
        if not re.fullmatch(r"[A-Z]{2}",state):
            raise ValueError("invalid state")
        record={"id":"fdic-"+fund+"-"+day.isoformat(),"country":"US","entity":name,
                "industry":"banking","event_type":"OFFICIAL_FAILED_BANK_LIST_ENTRY",
                "event_date":day.isoformat(),"cert":cert,"fund":fund,
                "city":row["City"].strip(),"state":state,
                "acquiring_institution":row["Acquiring Institution"].strip(),
                "source":"FDIC","source_url":PUBLIC_LIST,
                "risk_prediction":False}
        key=record["id"]
        if key in out and out[key]!=record:
            raise ValueError("conflicting failed bank entries")
        out[key]=record
    if not out:
        raise ValueError("empty historical list is not zero failures")
    return sorted(out.values(),key=lambda r:(r["event_date"],r["id"]),reverse=True)

def collect(now, *, reader=fetch):
    records=parse(reader(),now)
    return {"schema":"WMM_FDIC_OBSERVATIONS_V1","status":"OFFICIAL_LIST_PARSED",
            "observed_at":now.isoformat(),"scope":"US_FDIC_FAILED_BANK_LIST_ONLY",
            "coverage_complete":False,"real_time_verified":False,"production_deployed":False,
            "source_count":len(records),"events":records}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--read-public-fdic",action="store_true",required=True)
    p.parse_args()
    try:
        print(json.dumps(collect(dt.datetime.now(dt.timezone.utc)),ensure_ascii=True))
    except (OSError,ValueError,csv.Error) as exc:
        print(json.dumps({"status":"HOLD_FDIC_SOURCE_ERROR","error_type":type(exc).__name__,"events":None}))
        raise SystemExit(2)
