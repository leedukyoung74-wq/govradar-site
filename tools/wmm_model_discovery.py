"""Offline discovery ledger; discovered models cannot become runnable here."""
from datetime import datetime, timedelta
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
