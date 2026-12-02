#!/usr/bin/env python3
"""Bounded, keyless World Bank indicator collection. Public statistics only.
No per-country fan-out, no paid API, no invented observations or parent substitution.
Output remains a source observation, not an AI cross-validated business fact.
"""
import argparse
import datetime as dt
import json
import math
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
ROOT=Path(__file__).resolve().parents[1]
# (indicator, exact label, unit, related WMM sectors; broader context, not sector size)
INDICATORS={
    "NV.AGR.TOTL.ZS":("Agriculture, forestry and fishing, value added","% of GDP",["01","02"]),
    "NV.IND.MANF.ZS":("Manufacturing, value added","% of GDP",["03","16","17","18","27","31","32"]),
    "NV.IND.TOTL.ZS":("Industry including construction, value added","% of GDP",["04","10"]),
    "EG.ELC.ACCS.ZS":("Access to electricity","% of population",["06"]),
    "EG.FEC.RNEW.ZS":("Renewable energy consumption","% of total final energy consumption",["07"]),
    "IT.NET.USER.ZS":("Individuals using the Internet","% of population",["19","33"]),
    "SL.AGR.EMPL.ZS":("Employment in agriculture","% of total employment",["01"]),
    "SH.XPD.CHEX.GD.ZS":("Current health expenditure","% of GDP",["25"]),
    "GB.XPD.RSDV.GD.ZS":("Research and development expenditure","% of GDP",["20","26","28"]),
    "NE.TRD.GNFS.ZS":("Trade","% of GDP",["34"]),
    "SH.H2O.BASW.ZS":("People using at least basic drinking water services","% of population",["36"]),
    "FS.AST.PRVT.GD.ZS":("Domestic credit to private sector","% of GDP",["21"]),
}
def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def endpoint(code):
    if code not in INDICATORS: raise ValueError("unknown indicator")
    return "https://api.worldbank.org/v2/country/all/indicator/"+code+"?format=json&source=2&mrnev=1&per_page=400"
def geography(root=ROOT):
    def read(p): return json.loads((root/p).read_text(encoding="utf-8"))
    national={x["iso"] for x in read("src/countries_meta.json")}
    # Exact WB geographic coverage only. No parent-country numbers copied to a region.
    region={x["iso"] for x in read("src/regions.json")}
    aliases={"HKG":"CN-HK","MAC":"CN-MO","PRI":"US-PR","GRL":"DK-GL","FRO":"DK-FO","NCL":"FR-NC"}
    result={k:v for k,v in read("tools/iso3.json").items() if v in national}
    result.update({k:v for k,v in aliases.items() if v in region})
    return result
def parse(payload, code, mapping, year):
    if not isinstance(payload,list) or len(payload)!=2 or not isinstance(payload[0],dict) or not isinstance(payload[1],list):
        raise ValueError("invalid WB response")
    if int(payload[0].get("pages",0))!=1:
        raise ValueError("incomplete paginated response")
    result={}
    for row in payload[1]:
        geo=mapping.get(row.get("countryiso3code"))
        if not geo: continue
        if row.get("indicator",{}).get("id")!=code: raise ValueError("indicator mismatch")
        v=row.get("value"); y=str(row.get("date",""))
        if v is None: continue
        if type(v) not in (int,float) or not math.isfinite(v) or not y.isdigit() or not 1960<=int(y)<=year:
            raise ValueError("invalid observation")
        if geo in result: raise ValueError("duplicate observation")
        result[geo]={"value":v,"year":int(y)}
    if not result: raise ValueError("no eligible observation")
    return result
def download(url):
    # Fixed allowlisted endpoint, limited response size and timeout.
    req=Request(url,headers={"User-Agent":"WMM-Industry-Statistics/1.0","Accept":"application/json"})
    with urlopen(req,timeout=20) as res:
        if not res.geturl().startswith("https://api.worldbank.org/"):
            raise ValueError("unexpected redirect")
        data=res.read(4*1024*1024+1)
        if len(data)>4*1024*1024: raise ValueError("response too large")
        return json.loads(data)
def transient_error(ex):
    """Only network/HTTP service faults are eligible for one bounded retry.
    Invalid schema, unknown indicators or known missing observations must HOLD.
    """
    if isinstance(ex, HTTPError):
        return ex.code in (408, 429, 500, 502, 503, 504)
    return isinstance(ex, (TimeoutError, ConnectionError, URLError))


def collect(mapping, old=None, fetch=download, pause=time.sleep, limit=12):
    prior=(old or {}).get("indicators",{})
    out={}
    for index,(code,(label,unit,sectors)) in enumerate(INDICATORS.items()):
        if index>=limit: break
        base={"label":label,"unit":unit,"related_industries":sectors,"relationship":"CONTEXT_INDICATOR_NOT_EXACT_INDUSTRY_SIZE",
              "source_url":endpoint(code),"checked_at":stamp()}
        attempts=0
        last_error=None
        for attempt in range(2):
            attempts+=1
            try:
                values=parse(fetch(endpoint(code)),code,mapping,dt.datetime.now(dt.timezone.utc).year)
                out[code]={**base,"status":"SOURCE_RESPONSE_OK","last_success":stamp(),
                           "attempts":attempts,"observations":values}
                last_error=None
                break
            except Exception as ex:
                last_error=ex
                if attempt == 0 and transient_error(ex):
                    pause(2)
                    continue
                break
        if last_error is not None:
            p=prior.get(code,{})
            detail={"error":type(last_error).__name__}
            if isinstance(last_error,HTTPError):
                detail["http_status"]=last_error.code
            out[code]={**base,"status":"DELAYED" if p.get("observations") else "FAILED",
                       **detail,"attempts":attempts,
                       "last_success":p.get("last_success"),"observations":p.get("observations",{})}
        if index+1<limit: pause(1)
    return {"schema":1,"source":"World Bank WDI","status":"SOURCE_OBSERVATIONS_NOT_INDEPENDENTLY_VERIFIED",
            "checked_at":stamp(),"indicators":out,
            "successful_indicators":sum(x["status"]=="SOURCE_RESPONSE_OK" for x in out.values())}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--previous",type=Path)
    p.add_argument("--limit",type=int,choices=range(1,len(INDICATORS)+1),default=len(INDICATORS))
    a=p.parse_args()
    old=json.loads(a.previous.read_text(encoding="utf-8")) if a.previous and a.previous.is_file() else {}
    result=collect(geography(),old,limit=a.limit)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.output.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    os.replace(tmp,a.output)
    print("World Bank indicators with valid response:",result["successful_indicators"],"/",len(result["indicators"]))
    # Machine-readable artifact plus bounded public code/status logging:
    # never imply 12/12 freshness when any source request or schema failed.
    for code,row in result["indicators"].items():
        if row["status"]!="SOURCE_RESPONSE_OK":
            print("WDI SOURCE HOLD:",code,row["status"],row.get("error","UNKNOWN"),
                  "HTTP",row.get("http_status","-"),"attempts",row.get("attempts",0))
    return 0 if result["successful_indicators"]==len(result["indicators"]) else 1
if __name__=="__main__":
    raise SystemExit(main())
