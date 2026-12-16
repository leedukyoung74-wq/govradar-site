"""One-shot public API evidence probe; no production feed writes or credentials.
Only structural evidence is emitted, never full source records or contact data.
"""
import json
import urllib.request
import urllib.error
from urllib.parse import urlsplit, urlencode
import xml.etree.ElementTree as ET
import re

MAX_BYTES = 2 * 1024 * 1024
TIMEOUT = 10
CO = "https://www.datos.gov.co/resource/p6dx-8zbt.json?" + urlencode({"$limit": 1})
UY = "https://www.comprasestatales.gub.uy/ocds/rss"
ALLOWED = {"www.datos.gov.co", "www.comprasestatales.gub.uy"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def fetch(url):
    u=urlsplit(url)
    if u.scheme!="https" or u.netloc not in ALLOWED or u.fragment:
        raise ValueError("unexpected target")
    op=urllib.request.build_opener(NoRedirect())
    req=urllib.request.Request(url,headers={"User-Agent":"WMM-GOV-RADAR-public-evidence/1.0",
        "Accept":"application/json, application/rss+xml, application/xml, text/xml"})
    try:
        with op.open(req,timeout=TIMEOUT) as r:
            data=r.read(MAX_BYTES+1)
            return {"http_status":r.status,"media_type":r.headers.get_content_type(),
                    "bytes":len(data),"oversize":len(data)>MAX_BYTES},data[:MAX_BYTES]
    except urllib.error.HTTPError as e:
        return {"http_status":e.code,"result":"HTTP_ERROR_OR_REDIRECT"},b""
    except (OSError,TimeoutError) as e:
        return {"result":"NETWORK_ERROR","error_type":type(e).__name__},b""

def inspect_co(body):
    obj=json.loads(body)
    if not isinstance(obj,list) or len(obj)>1 or any(not isinstance(x,dict) for x in obj):
        return {"result":"UNEXPECTED_SCHEMA"}
    if not obj:
        return {"result":"EMPTY_SAMPLE","row_count":0}
    row=obj[0]
    # Values and field names outside the expected data dictionary are not emitted.
    expected=("id_del_proceso","estado_del_procedimiento","estado_de_apertura",
              "adjudicado","fase","modalidad_de_contratacion","fecha_de_recepcion_de",
              "urlproceso","nombre_del_procedimiento","entidad")
    return {"result":"JSON_ROW_SHAPE","row_count":1,"field_count":len(row),
            "expected_field_types":{k:type(row[k]).__name__ for k in expected if k in row},
            "missing_expected_fields":[k for k in expected if k not in row]}

def inspect_uy(body):
    if b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
        return {"result":"XML_DTD_REJECTED"},None
    root=ET.fromstring(body)
    if root.tag!="rss":
        return {"result":"UNEXPECTED_XML_ROOT"},None
    entries=root.findall("./channel/item")
    links=[]
    for x in entries:
        link=(x.findtext("link") or "").strip()
        u=urlsplit(link)
        if (u.scheme in ("http","https") and u.netloc=="www.comprasestatales.gub.uy"
            and re.fullmatch(r"/ocds/release/[A-Za-z0-9_-]+/?",u.path)
            and not u.query and not u.fragment):
            # Require HTTPS for actual requests, even if feed advertises HTTP.
            links.append("https://www.comprasestatales.gub.uy"+u.path)
    return {"result":"RSS_SHAPE","entries":len(entries),"matching_release_links":len(links)},links[0] if links else None

def inspect_release(body):
    j=json.loads(body)
    if not isinstance(j,dict) or not isinstance(j.get("releases"),list):
        return {"result":"UNEXPECTED_RELEASE_SCHEMA"}
    rows=j["releases"]
    fields=("ocid","id","date","tag","tender","awards")
    return {"result":"RELEASE_PACKAGE_SHAPE","releases":len(rows),
      "ocds_fields":{k:sum(isinstance(x,dict) and k in x for x in rows) for k in fields},
      "tender_deadline_fields":sum(isinstance(x,dict) and isinstance(x.get("tender"),dict)
        and isinstance(x["tender"].get("tenderPeriod"),dict)
        and "endDate" in x["tender"]["tenderPeriod"] for x in rows)}

def probe():
    report={"schema":"wmm.public_api_probe.v1","review_only":True,"production_import":False,
            "open_verified":False,"requests":0}
    def call(url,fn):
        report["requests"]+=1
        info,body=fetch(url)
        result=None
        if body and not info.get("oversize") and info.get("http_status")==200:
            try:
                parsed=fn(body)
                if isinstance(parsed,tuple): parsed,result=parsed
                info.update(parsed)
            except (ValueError,TypeError,ET.ParseError):
                info["result"]="PARSE_ERROR"
        return info,result
    report["CO"],_=call(CO,inspect_co)
    report["UY_RSS"],link=call(UY,inspect_uy)
    if link: report["UY_RELEASE"],_=call(link,inspect_release)
    print(json.dumps(report,ensure_ascii=False,sort_keys=True))
    return report

if __name__=="__main__":
    probe()
