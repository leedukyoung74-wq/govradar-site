#!/usr/bin/env python3
"""Read-only, bounded Finances One reconciliation pilot. Never publishes notices.

Official API contract: https://financesone.worldbank.org/api-explorer?id=DS00979
A dataset record is not proof a notice remains open. No requests during a known
primary-host cooldown; no redirects, retries, bulk downloads or credentials.
Default two requests; explicit tail diagnostic at most three.
"""
import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import pathlib
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

import source_health as sh
import source_health_state as st

PRIMARY = "https://search.worldbank.org/api/v2/procnotices"
ALTERNATE = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice"
DOC = "https://financesone.worldbank.org/api-explorer?id=DS00979"
MAX = 1024 * 1024
MAX_ROWS = 20
OP = re.compile(r"OP[0-9]{8,12}", re.ASCII)
PROJECT = re.compile(r"P[0-9]{6}", re.ASCII)
MONTHS = ("Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec")


def day(value):
    if not isinstance(value, str) or not value.strip():
        return None
    s = value.strip()
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        pass
    for fmt in ("%d-%b-%Y", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def notice_id(row, alternate=False):
    # Finances One numeric ID is not assumed equal to the Search API OP ID.
    if not alternate:
        value = row.get("id")
        return value if isinstance(value, str) and OP.fullmatch(value) else None
    url = row.get("url")
    if not isinstance(url, str):
        return None
    try:
        p = urllib.parse.urlsplit(url)
        if (p.scheme != "https" or p.hostname != "projects.worldbank.org"
                or p.username or p.password or p.port is not None):
            return None
    except ValueError:
        return None
    m = re.fullmatch(r"/en/projects-operations/procurement-detail/(OP[0-9]{8,12})/?", p.path)
    return m.group(1) if m else None


def normalized(row, alternate=False):
    if not isinstance(row, dict):
        raise ValueError("non-object record")
    pid = row.get("project_id")
    if not isinstance(pid, str) or not PROJECT.fullmatch(pid):
        pid = None
    typ = row.get("notice_type")
    typ = " ".join(typ.casefold().split()) if isinstance(typ,str) and typ.strip() else None
    return {"id":notice_id(row,alternate), "project_id":pid, "notice_type":typ,
            "published":day(row.get("publication_date" if alternate else "submission_date")),
            "deadline":day(row.get("deadline_date" if alternate else "submission_deadline_date"))}


def unique(rows, alternate=False):
    out = {}
    for raw in rows:
        row = normalized(raw, alternate)
        if row["id"] is None:
            continue
        if row["id"] in out:
            raise ValueError("duplicate notice identity")
        out[row["id"]] = row
    return out


def compare(primary, alternate, today):
    if not isinstance(primary, list) or not isinstance(alternate,list) or len(primary)>MAX_ROWS or len(alternate)>MAX_ROWS:
        raise ValueError("invalid or oversized sample")
    a,b = unique(primary),unique(alternate,True)
    ids = sorted(a.keys() & b.keys())
    exact, conflicts, incomplete = 0, [], 0
    for i in ids:
        fields = ("project_id","notice_type","published","deadline")
        if any(a[i][k] is None or b[i][k] is None for k in fields):
            incomplete += 1
            continue
        diff = [k for k in fields if a[i][k]!=b[i][k]]
        if diff:
            conflicts.append({"id_sha256":hashlib.sha256(i.encode()).hexdigest(),"fields":diff})
        else:
            exact += 1
    dates = [x["published"] for x in b.values() if x["published"]]
    newest = max(dates,default=None)
    fresh = bool(newest and dt.timedelta(0)<=today-newest<=dt.timedelta(days=7))
    return {"primary_rows":len(primary),"alternate_rows":len(alternate),
            "primary_identifiable":len(a),"alternate_identifiable":len(b),
            "overlap":len(ids),"exact_field_matches":exact,"conflicts":conflicts,
            "incomplete_matches":incomplete,"alternate_latest_sample_publication":newest.isoformat() if newest else None,
            "recent_sample_only":fresh,"publication_approved":False,"automatic_substitution_allowed":False,
            "verdict":"SAMPLE_MATCH_REVIEW_REQUIRED" if exact and not conflicts and not incomplete and fresh else "HOLD_INSUFFICIENT_OR_CONFLICTING_EVIDENCE"}


def get(base, params):
    if base not in (PRIMARY, ALTERNATE):
        raise ValueError("unapproved endpoint")
    url = base+"?"+urllib.parse.urlencode(params)
    host = urllib.parse.urlsplit(base).hostname
    addresses = {a[4][0] for a in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)}
    if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("non-public address")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),sh.NoRedirect())
    req=urllib.request.Request(url,headers={"User-Agent":"WMM-SourceQA/1.0","Accept":"application/json","Accept-Encoding":"identity"})
    with opener.open(req,timeout=15) as r:
        body=r.read(MAX+1)
        if r.status!=200 or len(body)>MAX:
            raise ValueError("response status or size")
        media=r.headers.get("Content-Type","").split(";")[0].strip().lower()
        if media not in ("application/json","text/plain"):
            raise ValueError("unexpected content type")
        obj=json.loads(body)
        if not isinstance(obj,dict):
            raise ValueError("unexpected response root")
        return obj, {"http":r.status,"content_type":media,"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}


def pilot(health, registry, now, transport=get, tail=False):
    st.validate_report(health)
    result={"schema":"wmm.wb_alternate_review.v1","checked_at":sh.stamp(now),
            "official_documentation":DOC,"publication_approved":False,
            "automatic_substitution_allowed":False,"requests":0,"steps":[]}
    if now < st.clock(health["generated_at"]):
        raise ValueError("future state")
    if sh.host_defer_until(health["sources"],PRIMARY,now):
        return {**result,"verdict":"HOLD_PRIMARY_COOLDOWN"}
    if "INT-WB-NOTICES" not in {s[0] for s in sh.approved_pilot(registry)}:
        return {**result,"verdict":"HOLD_PRIMARY_POLICY"}
    try:
        result["requests"]+=1
        obj,meta=transport(PRIMARY,{"format":"json","rows":5,"os":0,"srt":"submission_date","order":"desc"})
        rows=obj.get("procnotices")
        result["steps"].append({"route":"primary",**meta})
        if not isinstance(rows,list) or not rows or len(rows)>5:
            raise ValueError("primary sample invalid")
        a=unique(rows)
        target=next((x for x in a.values() if x["project_id"] and x["published"] and x["published"]<=now.date()),None)
        if not target:
            return {**result,"verdict":"HOLD_PRIMARY_IDENTITY_MISSING"}
        d=target["published"]
        # Official API docs use DD-MMM-YYYY. Limit output to 20 records.
        result["requests"]+=1
        params={"datasetId":"DS00979","resourceId":"RS00909","type":"json"}
        if tail:
            # Official pagination: determine count with one record, then request
            # only the last page. No exhaustive scan or guessed pagination.
            first,meta=transport(ALTERNATE,{**params,"top":1,"skip":0})
            count=first.get("count")
            result["steps"].append({"route":"alternate_count",**meta})
            if type(count) is not int or not 1<=count<=1000000 or not isinstance(first.get("data"),list) or len(first["data"])!=1:
                return {**result,"verdict":"HOLD_ALTERNATE_COUNT_INVALID"}
            result["dataset_reported_count"]=count
            result["requests"]+=1
            alt,meta=transport(ALTERNATE,{**params,"top":MAX_ROWS,"skip":max(0,count-MAX_ROWS)})
            result["steps"].append({"route":"alternate_tail",**meta})
        else:
            alt,meta=transport(ALTERNATE,{**params,"top":MAX_ROWS,
                               "project_id":target["project_id"],"publication_date":f"{d.day:02d}-{MONTHS[d.month-1]}-{d.year}"})
            result["steps"].append({"route":"alternate",**meta})
        data=alt.get("data")
        if not isinstance(data,list) or len(data)>MAX_ROWS:
            raise ValueError("alternate sample invalid")
        result["returned_field_names"]=sorted({k for x in data if isinstance(x,dict) for k in x})[:50]
        result.update(compare(rows,data,now.date()))
        if not tail:
            outside=sum(1 for row in data if normalized(row,True)["project_id"]!=target["project_id"] or normalized(row,True)["published"]!=d)
            result["outside_requested_filter"]=outside
            if outside:
                result["verdict"]="HOLD_ALTERNATE_FILTER_MISMATCH"
        else:
            result["tail_order_not_guaranteed_by_publication_date"]=True
    except urllib.error.HTTPError as e:
        result.update(verdict="HOLD_HTTP_ERROR",http=e.code,rate_limited=e.code==429 or (e.code==503 and bool(e.headers and e.headers.get("Retry-After"))))
    except (ValueError,TypeError,TimeoutError,OSError,urllib.error.URLError) as e:
        result.update(verdict="HOLD_READBACK_FAILURE",error_type=type(e).__name__)
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("state_repo",type=pathlib.Path)
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--tail",action="store_true",help="explicit bounded diagnostic, not automatic fallback")
    args=p.parse_args()
    state=st.read_committed(args.state_repo)
    registry=json.loads((sh.ROOT/"tools/sources/registry.json").read_text())
    result=pilot(state["report"],registry,dt.datetime.now(sh.UTC),tail=args.tail)
    sh.atomic_write(args.output,result)
    print("QA57_RECONCILE "+json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
