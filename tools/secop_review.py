"""SECOP II review policy for explicitly mapped, supplied public records.

The official catalogue includes historical, direct and awarded procedures.
A visible 'Abierto' or phase alone is not sufficient. Eight API columns were
confirmed in one bounded live sample; export clock semantics remain unverified.
No HTTP or publishing.
"""
import re
from urllib.parse import urlsplit, parse_qs, urlencode
import deadline as DL

PROCESS = re.compile(r"CO1\.REQ\.\d+")
NOTICE = re.compile(r"CO1\.NTC\.\d+")
# Conservative subset, not a claim of complete modality coverage.
COMPETITIVE = {"licitación pública","mínima cuantía","selección abreviada de menor cuantía",
               "concurso de méritos abierto","selección abreviada subasta inversa"}

def review_record(row, now):
    """Normalized review fields, not asserted Socrata JSON field mappings."""
    def held(reason):
        return {"decision":"HOLD","reason":reason,"production_import":False,"open_verified":False}
    if not isinstance(row,dict):
        return held("malformed")
    def val(k):
        v=row.get(k)
        return v.strip() if isinstance(v,str) else ""
    if not PROCESS.fullmatch(val("process_id")):
        return held("process_identity")
    if val("status").casefold()!="publicado" or val("opening").casefold()!="abierto":
        return held("procedure_status")
    if val("awarded").casefold()!="no":
        return held("award_state")
    if val("phase").casefold()!="presentación de oferta" or val("modality").casefold() not in COMPETITIVE:
        return held("procedure_scope")
    at=val("deadline_at")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})",at):
        return held("deadline_offset_unverified")
    if DL.state({"deadline_at":at},now)!="open":
        return held("deadline_closed_or_invalid")
    try:
        u=urlsplit(val("notice_url"))
        q=parse_qs(u.query,keep_blank_values=True)
        ids=q.get("noticeUID",[])
        if (u.scheme!="https" or u.netloc.lower()!="community.secop.gov.co" or
            u.path!="/Public/Tendering/OpportunityDetail/Index" or
            len(ids)!=1 or not NOTICE.fullmatch(ids[0])):
            return held("official_notice_identity")
    except ValueError:
        return held("official_notice_identity")
    return {"decision":"REVIEW_CANDIDATE","process_id":val("process_id"),
            "notice_url":"https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?"+urlencode({"noticeUID":ids[0]}),
            "deadline_at":at,"iso":"CO","production_import":False,"open_verified":False}

def review_rows(rows, now):
    if not isinstance(rows,list) or len(rows)>1000:
        raise ValueError("bounded review input required")
    by={}
    for r in rows:
        k=r.get("process_id") if isinstance(r,dict) else None
        if not isinstance(k,str) or not PROCESS.fullmatch(k.strip()):
            continue
        by.setdefault(k.strip(),[]).append(r)
    out=[]
    for k, versions in sorted(by.items()):
        verdicts=[review_record(x,now) for x in versions]
        first=verdicts[0]
        if any(x!=first for x in verdicts[1:]):
            first={"decision":"HOLD","reason":"conflicting_process_versions","production_import":False,"open_verified":False}
        out.append({"process_id":k,**first})
    return {"review_only":True,"production_import":False,"network_requests":0,"records":out}

# Confirmed from official dataset metadata and projected sample:
# GitHub evidence run 49830810175, job 153537964495 (2026-12-16T15:18Z).
API_FIELDS = {
    "process_id":"id_del_proceso",
    "status":"estado_del_procedimiento",
    "opening":"estado_de_apertura_del_proceso",
    "awarded":"adjudicado",
    "phase":"fase",
    "modality":"modalidad_de_contratacion",
    "deadline_at":"fecha_de_recepcion_de",
    "notice_url":"urlproceso",
}
API_SCHEMA_EVIDENCE = "https://github.com/leedukyoung74-wq/govradar-site/actions/runs/49830810175/job/153537964495"
SCHEDULE_CLOCK_REFERENCE = "https://www.colombiacompra.gov.co/base-conocimiento/configuracion-de-cuentas-secop-ii-2"
FLOATING = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?")

def normalize_api_record(row):
    """Strictly project only the eight evidenced columns; URL is a Socrata object."""
    if not isinstance(row,dict):
        return {}
    out={k:row.get(v) for k,v in API_FIELDS.items()}
    u=out["notice_url"]
    out["notice_url"]=u.get("url") if isinstance(u,dict) and isinstance(u.get("url"),str) else None
    return out

def review_api_rows(rows, now):
    """Review raw SECOP rows, never assume a floating API timestamp is local.
    A UTC-5 interpretation is a diagnostic hypothesis, not an accepted deadline.
    """
    if not isinstance(rows,list) or len(rows)>1000:
        raise ValueError("bounded review input required")
    groups={}
    invalid=0
    for raw in rows:
        row=normalize_api_record(raw)
        sid=row.get("process_id")
        if not isinstance(sid,str) or not PROCESS.fullmatch(sid.strip()):
            invalid+=1
            continue
        groups.setdefault(sid.strip(),[]).append(row)
    records=[]
    for sid, versions in sorted(groups.items()):
        row=versions[0]
        if any(v!=row for v in versions[1:]):
            verdict={"decision":"HOLD","reason":"conflicting_process_versions","production_import":False,"open_verified":False}
        else:
            verdict=review_record(row,now)
            stamp=row.get("deadline_at")
            if isinstance(stamp,str) and FLOATING.fullmatch(stamp):
                candidate=review_record({**row,"deadline_at":stamp+"-05:00"},now)
                if candidate["decision"]=="REVIEW_CANDIDATE":
                    verdict={**verdict,"decision":"HOLD","reason":"api_clock_requires_original_notice_match",
                             "tentative_deadline_at":candidate["deadline_at"],
                             "tentative_notice_url":candidate["notice_url"],
                             "clock_reference":SCHEDULE_CLOCK_REFERENCE}
                else:
                    # Retain the actual failed condition rather than masking
                    # invalid, expired or mismatched notices as a clock issue.
                    verdict={**candidate,"decision":"HOLD",
                             "reason":"floating_"+candidate["reason"]}
        records.append({"process_id":sid,**verdict})
    return {"review_only":True,"production_import":False,"open_verified":False,
            "network_requests":0,"input_rows":len(rows),"invalid_identity_rows":invalid,
            "schema_evidence":API_SCHEMA_EVIDENCE,"records":records}
