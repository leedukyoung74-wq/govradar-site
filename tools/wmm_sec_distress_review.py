"""Read-only SEC company submissions classifier: review leads, not insolvency verdicts."""
import datetime as dt
import json
import re

ITEMS={"1.03":"BANKRUPTCY_OR_RECEIVERSHIP_DISCLOSURE_REVIEW",
       "2.04":"FINANCIAL_OBLIGATION_TRIGGER_DISCLOSURE_REVIEW"}
CIK=re.compile(r"[0-9]{10}")
ACCESSION=re.compile(r"[0-9]{10}-[0-9]{2}-[0-9]{6}")

def extract(payload, cik, now, *, lookback_days=7):
    """Parse official submissions JSON supplied by a separately controlled reader.
    An item code is a disclosure topic, not confirmation of default or bankruptcy.
    No network, predictions, writes or scheduling in this function.
    """
    if not isinstance(cik,str) or not CIK.fullmatch(cik) or int(cik)==0:
        raise ValueError("invalid CIK")
    if not isinstance(now,dt.datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("aware clock required")
    if type(lookback_days) is not int or not 1<=lookback_days<=90:
        raise ValueError("invalid review window")
    if not isinstance(payload,dict) or str(payload.get("cik","")).zfill(10)!=cik:
        raise ValueError("issuer mismatch")
    name=payload.get("name")
    if not isinstance(name,str) or not name.strip() or len(name)>300:
        raise ValueError("invalid issuer name")
    sic=payload.get("sic")
    sic=sic if isinstance(sic,str) and re.fullmatch(r"[0-9]{4}",sic) else None
    recent=payload["filings"]["recent"]
    keys=("form","filingDate","accessionNumber","items")
    columns=[recent.get(k) for k in keys]
    if any(not isinstance(c,list) for c in columns) or len({len(c) for c in columns})!=1 or len(columns[0])>10000:
        raise ValueError("invalid SEC recent columns")
    rows={}
    today=now.astimezone(dt.timezone.utc).date()
    for form, filing, accession, items in zip(*columns):
        if form not in ("8-K","8-K/A"):
            continue
        if not all(isinstance(v,str) for v in (filing,accession,items)) or not ACCESSION.fullmatch(accession):
            raise ValueError("invalid filing evidence")
        day=dt.date.fromisoformat(filing)
        if day>today:
            raise ValueError("future filing")
        if (today-day).days>lookback_days:
            continue
        codes={v.strip() for v in items.split(",")}
        for code in sorted(codes & ITEMS.keys()):
            key=accession+":"+code
            record={"id":key,"country":"US","issuer":name,"cik":cik,"sic":sic,
                    "event_type":ITEMS[code],"filing_date":filing,"form":form,"item_code":code,
                    "source_url":"https://www.sec.gov/Archives/edgar/data/"+str(int(cik))+"/"+accession.replace("-","")+"/"+accession+"-index.htm",
                    "status":"DISCLOSURE_REVIEW_REQUIRED","bankruptcy_confirmed":False,
                    "default_confirmed":False,"risk_prediction":False}
            if key in rows and rows[key]!=record:
                raise ValueError("conflicting filing evidence")
            rows[key]=record
    return {"status":"REVIEW_LEADS_ONLY","coverage":"SINGLE_ISSUER_RECENT_SUBMISSIONS",
            "observed_at":now.isoformat(),"real_time_verified":False,"coverage_complete":False,
            "events":sorted(rows.values(),key=lambda r:(r["filing_date"],r["id"]),reverse=True)}
