"""One-shot public SECOP clock comparison. No production imports or raw row logs.
One projected API request and at most one exact, public notice URL GET.
Only explicit offer-deadline rows with explicit UTC-05:00 are compared.
"""
import datetime as dt
from html.parser import HTMLParser
import json
import re
import unicodedata
import urllib.request
import urllib.error
from urllib.parse import urlencode, urlsplit, parse_qs
from collections import Counter
import secop_review as S

BASE="https://www.datos.gov.co/resource/p6dx-8zbt.json"
MAX_BYTES=2*1024*1024
LABELS={"fecha limite de presentacion de ofertas","fecha limite para la presentacion de ofertas",
        "presentacion de ofertas","fecha de presentacion de ofertas","presentacion de ofertas (cierre)"}
def norm(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",s)
                              if not unicodedata.combining(c)).casefold().split())
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
def fetch(url,kind):
    p=urlsplit(url)
    if p.scheme!="https" or p.fragment or p.username or p.password:
        raise ValueError("unsafe URL")
    if kind=="api":
        if p.netloc!="www.datos.gov.co" or p.path!="/resource/p6dx-8zbt.json":
            raise ValueError("unexpected API")
    elif kind=="notice":
        ids=parse_qs(p.query).get("noticeUID",[])
        if (p.netloc!="community.secop.gov.co" or p.path!="/Public/Tendering/OpportunityDetail/Index"
            or len(ids)!=1 or not S.NOTICE.fullmatch(ids[0]) or set(parse_qs(p.query))!={"noticeUID"}):
            raise ValueError("unexpected notice")
    else:
        raise ValueError("unexpected request type")
    req=urllib.request.Request(url,headers={"User-Agent":"WMM-GOV-RADAR-public-evidence/1.0",
        "Accept":"application/json" if kind=="api" else "text/html,application/xhtml+xml"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as r:
            data=r.read(MAX_BYTES+1)
            return {"http_status":r.status,"media_type":r.headers.get_content_type(),
                    "bytes":len(data),"oversize":len(data)>MAX_BYTES},data[:MAX_BYTES]
    except urllib.error.HTTPError as e:
        return {"http_status":e.code,"result":"HTTP_ERROR_OR_REDIRECT"},b""
    except OSError as e:
        return {"result":"NETWORK_ERROR","error_type":type(e).__name__},b""

class TableRows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[];self.rows=[];self.text=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","template"):self.skip+=1
        if self.skip:return
        if tag=="tr":self.stack.append({"cells":[],"cell":None})
        elif tag in ("td","th") and self.stack:self.stack[-1]["cell"]=[]
    def handle_endtag(self,tag):
        if tag in ("script","style","template"):
            self.skip=max(0,self.skip-1);return
        if self.skip or not self.stack:return
        row=self.stack[-1]
        if tag in ("td","th") and row["cell"] is not None:
            row["cells"].append(" ".join(" ".join(row["cell"]).split()))
            row["cell"]=None
        elif tag=="tr":
            self.rows.append(self.stack.pop()["cells"])
    def handle_data(self,data):
        if self.skip:return
        self.text.append(data)
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"].append(data)

# The offset must be adjacent to the timestamp in the same labeled cell.
STAMP=re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(AM|PM)?\s*\(\s*UTC\s*-\s*05:00\s*\)",re.I)
def cell_dates(s):
    out=set()
    for m in STAMP.finditer(s):
        day,month,year,hour,minute,second,ampm=m.groups()
        h=int(hour)
        if ampm:
            if not 1<=h<=12:continue
            h=h%12+(12 if ampm.upper()=="PM" else 0)
        try:
            out.add(dt.datetime(int(year),int(month),int(day),h,int(minute),int(second or 0),
                               tzinfo=dt.timezone(dt.timedelta(hours=-5))))
        except ValueError:continue
    return out
def compare_html(html,candidate):
    p=TableRows();p.feed(html)
    found=[];labels=0
    for cells in p.rows:
        if len(cells)>=2 and norm(cells[0]) in LABELS:
            labels+=1
            found.append(cell_dates(" ".join(cells[1:])))
    identity=bool(re.search(r"(?<![A-Za-z0-9.])"+re.escape(candidate["process_id"])+r"(?![A-Za-z0-9.])"," ".join(p.text)))
    dates=set().union(*found) if found else set()
    result={"schedule_label_rows":labels,"explicit_deadline_values":len(dates),
            "process_identity_visible":identity,"clock_match":False}
    if not labels or any(len(v)!=1 for v in found) or len(dates)!=1:
        return {**result,"result":"ORIGINAL_DEADLINE_UNVERIFIED"}
    try:api=dt.datetime.fromisoformat(candidate["tentative_deadline_at"])
    except ValueError:return {**result,"result":"API_DEADLINE_INVALID"}
    equal=next(iter(dates))==api
    return {**result,"clock_match":equal,"result":("SAMPLE_CLOCK_MATCH" if equal and identity else
         "CLOCK_VALUE_MATCH_IDENTITY_UNVERIFIED" if equal else "CLOCK_MISMATCH")}
def self_test():
    c={"process_id":"CO1.REQ.123","tentative_deadline_at":"2026-12-18T12:00:00-05:00"}
    h='<p>CO1.REQ.123</p><table><tr><td>Fecha límite de presentación de ofertas</td><td>18/12/2026 12:00 PM (UTC-05:00) Bogotá</td></tr></table>'
    assert compare_html(h,c)["result"]=="SAMPLE_CLOCK_MATCH"
    assert compare_html(h.replace("12:00 PM","1:00 PM"),c)["result"]=="CLOCK_MISMATCH"
    assert compare_html(h.replace("(UTC-05:00)",""),c)["result"]=="ORIGINAL_DEADLINE_UNVERIFIED"
    assert compare_html(h.replace("CO1.REQ.123","CO1.REQ.999"),c)["result"]=="CLOCK_VALUE_MATCH_IDENTITY_UNVERIFIED"
    assert compare_html(h.replace("</table>",'<tr><td>Presentación de ofertas</td><td>18/12/2026 1:00 PM (UTC-05:00)</td></tr></table>'),c)["result"]=="ORIGINAL_DEADLINE_UNVERIFIED"
def main():
    self_test()
    now=dt.datetime.now(dt.timezone.utc)
    local=now.astimezone(dt.timezone(dt.timedelta(hours=-5))).date()
    start=local.isoformat()+"T00:00:00"
    end=(local+dt.timedelta(days=7)).isoformat()+"T00:00:00"
    keys=S.API_FIELDS
    where=(keys["status"]+" = 'Publicado' AND "+keys["opening"]+" = 'Abierto' AND "+
           keys["awarded"]+" = 'No' AND "+keys["phase"]+" = 'Presentación de oferta' AND "+
           keys["deadline_at"]+" >= '"+start+"' AND "+keys["deadline_at"]+" < '"+end+"'")
    q={"$select":",".join(keys.values()),"$where":where,
       "$order":keys["deadline_at"]+" ASC,"+keys["process_id"]+" ASC","$limit":10}
    out={"schema":"wmm.secop_notice_clock_probe.v1","checked_at":now.isoformat(),"review_only":True,
         "production_import":False,"open_verified":False,"requests":1,"self_tests":5}
    info,body=fetch(BASE+"?"+urlencode(q),"api");out["api"]=info
    try:rows=json.loads(body) if info.get("http_status")==200 and not info.get("oversize") else None
    except (ValueError,TypeError):rows=None
    if not isinstance(rows,list) or len(rows)>10 or any(not isinstance(x,dict) for x in rows):
        out["result"]="API_SAMPLE_UNVERIFIED"
    else:
        review=S.review_api_rows(rows,now)
        records=review["records"]
        out["sample_rows"]=len(rows)
        out["review_reasons"]=dict(Counter(r.get("reason",r["decision"]) for r in records))
        picks=[r for r in records if r.get("reason")=="api_clock_requires_original_notice_match"]
        if not picks:out["result"]="NO_ELIGIBLE_CLOCK_REVIEW_CANDIDATE"
        else:
            c=picks[0]
            out["requests"]+=1
            info,body=fetch(c["tentative_notice_url"],"notice");out["notice"]=info
            if info.get("http_status")==200 and not info.get("oversize") and info.get("media_type") in ("text/html","application/xhtml+xml"):
                out.update(compare_html(body.decode("utf-8",errors="replace"),c))
            else:out["result"]="ORIGINAL_NOTICE_UNAVAILABLE"
    print(json.dumps(out,sort_keys=True))
if __name__=="__main__":
    main()
