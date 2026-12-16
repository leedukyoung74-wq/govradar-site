"""One-shot SECOP schema and projected candidate evidence; no live import.
All semantic mappings require unique official column labels. No raw row values,
titles, buyers, identifiers or contact data are emitted.
"""
import datetime as dt
import json
import re
import unicodedata
from collections import Counter
from urllib.parse import urlencode, urlsplit, parse_qs
from public_api_evidence_once import fetch

BASE="https://www.datos.gov.co"
DATASET="p6dx-8zbt"
LABELS={
 "process_id":"Id del Proceso",
 "status":"Estado del Procedimiento",
 "opening":"Estado de Apertura del Proceso",
 "awarded":"Adjudicado",
 "phase":"Fase",
 "modality":"Modalidad de Contratacion",
 "deadline_at":"Fecha de Recepcion de Respuestas",
 "notice_url":"URLProceso",
}
# Explicitly bounded safe categorical labels. Everything else is OTHER.
CATEGORIES={
 "status":{"publicado","seleccionado","adjudicado","cancelado","borrador"},
 "opening":{"abierto","cerrado"},
 "awarded":{"si","no"},
 "phase":{"presentacion de oferta","presentacion de interes","borrador"},
 "modality":{"licitacion publica","minima cuantia","seleccion abreviada de menor cuantia",
             "concurso de meritos abierto","seleccion abreviada subasta inversa","contratacion directa"},
}
def norm(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",str(s))
                              if not unicodedata.combining(c)).casefold().split())
def mapping(meta):
    if not isinstance(meta,dict) or meta.get("id")!=DATASET or not isinstance(meta.get("columns"),list):
        raise ValueError("unexpected dataset metadata")
    out={}
    for role,label in LABELS.items():
        found=[c for c in meta["columns"] if isinstance(c,dict) and norm(c.get("name",""))==norm(label)]
        if len(found)!=1:
            continue
        c=found[0]
        key=c.get("fieldName")
        typ=c.get("dataTypeName")
        if isinstance(key,str) and re.fullmatch(r"[a-z][a-z0-9_]*",key) and isinstance(typ,str) and re.fullmatch(r"[a-z_]+",typ):
            out[role]={"field":key,"type":typ}
    if len({v["field"] for v in out.values()})!=len(out):
        raise ValueError("duplicate mapped field")
    return out
def shape(row, m):
    v={k:row.get(c["field"]) for k,c in m.items()}
    out={}
    for k,allowed in CATEGORIES.items():
        n=norm(v.get(k) or "")
        out[k]=n if n in allowed else ("MISSING" if not n else "OTHER")
    deadline=v.get("deadline_at")
    if isinstance(deadline,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})",deadline):
        out["deadline_shape"]="OFFSET_EXPLICIT"
    elif isinstance(deadline,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?",deadline):
        out["deadline_shape"]="FLOATING_TIME"
    else:
        out["deadline_shape"]="MISSING_OR_OTHER"
    out["process_identity"]="MATCH" if re.fullmatch(r"CO1\.REQ\.\d+",str(v.get("process_id") or "")) else "OTHER"
    u=v.get("notice_url")
    out["url_shape"]=type(u).__name__
    raw=u.get("url") if isinstance(u,dict) else u
    try:
        p=urlsplit(raw if isinstance(raw,str) else "")
        ids=parse_qs(p.query).get("noticeUID",[])
        valid=(p.scheme=="https" and p.netloc.lower()=="community.secop.gov.co" and
               p.path=="/Public/Tendering/OpportunityDetail/Index" and len(ids)==1 and
               re.fullmatch(r"CO1\.NTC\.\d+",ids[0]))
    except ValueError:
        valid=False
    out["notice_identity"]="MATCH" if valid else "OTHER"
    return out
def main():
    out={"schema":"wmm.secop_schema_probe.v1","review_only":True,"production_import":False,
         "open_verified":False,"requests":0}
    def get(url):
        out["requests"]+=1
        info,body=fetch(url)
        if info.get("http_status")!=200 or info.get("oversize") or not body:
            return info,None
        try:
            return info,json.loads(body)
        except (ValueError,TypeError):
            return {**info,"result":"PARSE_ERROR"},None
    info,meta=get(BASE+"/api/views/"+DATASET+".json")
    out["metadata"]=info
    try:
        m=mapping(meta)
    except ValueError:
        out["result"]="METADATA_UNVERIFIED"
        print(json.dumps(out,sort_keys=True));return
    out["mapped_columns"]=m
    out["missing_roles"]=sorted(set(LABELS)-set(m))
    if out["missing_roles"]:
        out["result"]="INCOMPLETE_MAPPING"
        print(json.dumps(out,sort_keys=True));return
    # A short lookahead query is a sample only; floating timestamps have
    # unknown authoritative offset and must not become active opportunities.
    if m["deadline_at"]["type"] not in {"calendar_date","floating_timestamp","fixed_timestamp"}:
        out["result"]="DEADLINE_TYPE_UNVERIFIED"
        print(json.dumps(out,sort_keys=True));return
    d=dt.datetime.now(dt.timezone.utc).date()
    start=(d-dt.timedelta(days=1)).isoformat()+"T00:00:00"
    end=(d+dt.timedelta(days=7)).isoformat()+"T00:00:00"
    k=m["deadline_at"]["field"]
    where=m["status"]["field"]+" = 'Publicado' AND "+k+" >= '"+start+"' AND "+k+" < '"+end+"'"
    q={"$select":",".join(c["field"] for c in m.values()),"$where":where,"$order":k+" ASC","$limit":5}
    info,rows=get(BASE+"/resource/"+DATASET+".json?"+urlencode(q))
    out["sample"]=info
    if isinstance(rows,list) and len(rows)<=5 and all(isinstance(r,dict) for r in rows):
        out["sample_rows"]=len(rows)
        hist={}
        for row in rows:
            for key,val in shape(row,m).items():
                hist.setdefault(key,Counter())[val]+=1
        out["sample_shapes"]={k:dict(v) for k,v in hist.items()}
        out["result"]="PROJECTED_SAMPLE" if rows else "EMPTY_SAMPLE"
    else:
        out["result"]="SAMPLE_UNVERIFIED"
    print(json.dumps(out,sort_keys=True))
if __name__=="__main__":
    main()
