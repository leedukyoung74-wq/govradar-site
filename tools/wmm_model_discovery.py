"""Offline discovery ledger; discovered models cannot become runnable here."""
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
import re

# Explicitly scoped initial official publisher roots, not a verified web crawl.
OFFICIAL_ROOTS = {"ollama":"ollama.com","huggingface":"huggingface.co",
                  "github":"github.com"}
MAX_AGE = timedelta(hours=72)

def _source(url, root):
    if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 for c in url):
        raise ValueError("invalid source URL")
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname!=root or p.username or p.password or p.port not in (None,443) or p.fragment:
        raise ValueError("unapproved source URL")
    return url

def normalize_discovery(row, now):
    """Validate discovery metadata only; no network or trust promotion."""
    if not isinstance(row,dict) or not isinstance(now,datetime) or now.tzinfo is None:
        raise ValueError("invalid discovery or clock")
    mid=row.get("id")
    if not isinstance(mid,str) or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,160}",mid):
        raise ValueError("invalid model id")
    provider=row.get("provider")
    if not isinstance(provider,str) or provider not in OFFICIAL_ROOTS:
        raise ValueError("unknown discovery provider")
    source=_source(row.get("source_url"),OFFICIAL_ROOTS[provider])
    stamp=row.get("discovered_at")
    if not isinstance(stamp,str):
        raise ValueError("invalid timestamp")
    seen=datetime.fromisoformat(stamp.replace("Z","+00:00"))
    if seen.tzinfo is None or seen>now:
        raise ValueError("invalid timestamp")
    return {"id":mid,"provider":provider,"source_url":source,
            "discovered_at":seen.isoformat(),
            "status":"RESEARCH_DUE" if now-seen>MAX_AGE else "DISCOVERED_UNVERIFIED",
            "verified":False,"available":False,"license_ok":False,
            "security_ok":False,"cost_microusd":None,"samples":0,
            "execution_requested":False}

def build_ledger(records, now):
    if not isinstance(records,list) or len(records)>5000:
        raise ValueError("invalid discovery list")
    rows={}
    for raw in records:
        row=normalize_discovery(raw,now)
        key=(row["provider"],row["id"])
        if key in rows and rows[key]!=row:
            raise ValueError("conflicting discovery records")
        rows[key]=row
    return {"records":[rows[k] for k in sorted(rows)],"discovered_count":len(rows),
            "verified_count":0,"execution_requested":False}


def import_seed(seed, now):
    """Import a manual date-precision catalog snapshot as unverified discovery only."""
    if not isinstance(seed,dict) or seed.get("schema")!="WMM_DISCOVERY_SEED_V1" or seed.get("date_precision")!="day":
        raise ValueError("invalid seed schema")
    day=seed.get("observed_date")
    if not isinstance(day,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",day):
        raise ValueError("invalid observation day")
    # Conservative day boundary, not a claim of the exact discovery time.
    stamp=datetime.fromisoformat(day).replace(tzinfo=timezone.utc).isoformat()
    candidates=seed.get("candidates")
    sources=seed.get("sources")
    if not isinstance(candidates,list) or len(candidates)>5000 or not isinstance(sources,list) or len(sources)>500:
        raise ValueError("invalid seed lists")
    observed=set()
    for src in sources:
        if not isinstance(src,dict):
            raise ValueError("invalid source")
        url=src.get("url")
        if not isinstance(url,str):
            raise ValueError("invalid source URL")
        host=urlsplit(url).hostname
        if host not in OFFICIAL_ROOTS.values():
            raise ValueError("unapproved catalog host")
        _source(url,host)
        if url in observed:
            raise ValueError("duplicate source")
        observed.add(url)
    records=[]
    for row in candidates:
        if not isinstance(row,dict) or row.get("observed_on") not in observed:
            raise ValueError("unlinked candidate source")
        if row.get("category") not in ("coding","language","vision","embedding"):
            raise ValueError("unknown research category")
        records.append({**row,"discovered_at":stamp})
    result=build_ledger(records,now)
    result["observation_precision"]="day"
    result["source_page_count"]=len(observed)
    return result
