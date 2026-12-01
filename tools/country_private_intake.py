#!/usr/bin/env python3
"""Private offline intake for the existing encrypted country-overlay format.

Run from an authorized workstation, with an existing private directory outside
the public site/data Git trees. Audit mode does not read a key or write a bundle.
Prepare mode requires an independently reviewed, exact-input-hash attestation.
The attestation is an operator assertion, not a signature or proof of truth.
Never pushes, deploys, calls paid AI, or makes HTTP requests.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import tempfile
from pathlib import Path

import gpt_daily_split as split
import inbox_check as qa
from country_overlay import research_day

KST = dt.timezone(dt.timedelta(hours=9))
ISO = re.compile(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?")
ROOT = Path(__file__).resolve().parents[1]


def private_root(path):
    p = Path(path).resolve()
    # Refuse public/build/checkout targets, including the public data branch.
    if p == ROOT or (p.is_relative_to(ROOT) and not p.is_relative_to(ROOT/"private")):
        raise ValueError("USE_PRIVATE_DIRECTORY")
    if not p.is_dir() or (os.name != "nt" and p.stat().st_mode & 0o077):
        raise ValueError("PRIVATE_DIRECTORY_MUST_EXIST_AND_BE_RESTRICTED")
    if any((parent/".git").exists() for parent in (p,*p.parents)) and not p.is_relative_to(ROOT/"private"):
        raise ValueError("NO_OTHER_GIT_WORKTREE")
    return p


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assess(raw, work, today):
    with tempfile.TemporaryDirectory(prefix="country-intake-",dir=work) as t:
        p=Path(t)
        s=split.split(raw,p)
        result={"input_sha256":s["sha256"],"document_date":s["date"],"status":s["status"],
                "rows":{},"source_content_verified":False,"live_verified":False,
                "encrypted_bundle_created":False}
        if s["status"]!="SPLIT_OK" or not s["countries"]:
            result["status"]="NO_COUNTRY_DATA" if s["status"]=="SPLIT_OK" else s["status"]
            return result,{}
        data=json.loads(next((p/"country").glob("GPT_COUNTRY_*.json")).read_text(encoding="utf-8"))
        report=qa.run(p/"country",p/"qa",net=False)[0]
        accepted={}
        for code,value in data["countries"].items():
            # Public-safe report contains only codes and fixed state labels.
            if not ISO.fullmatch(code):
                result["rows"]["INVALID_CODE"]={"status":"STRUCTURAL_FAIL"}
                continue
            valid=report["countries"][code]["verdict"]=="PASS"
            try:
                day=research_day(value,today.isoformat())
                if day>data["date"]:
                    raise ValueError("AFTER_DOCUMENT_DATE")
            except (ValueError,TypeError):
                valid=False
            if valid:
                accepted[code]=value
            result["rows"][code]={"status":"AWAITING_INDEPENDENT_REVIEW" if valid else "STRUCTURAL_FAIL"}
        result["status"]="HOLD_REVIEW" if accepted else "NO_STRUCTURAL_PASS"
        return result,{"d1":accepted,"tr":{l:{c:data["tr"][l][c] for c in accepted} for l in qa.LANGS}}


def select_review(result,payload,review,today):
    if not isinstance(review,dict) or review.get("input_sha256")!=result["input_sha256"]:
        raise ValueError("REVIEW_HASH_MISMATCH")
    if not isinstance(review.get("reviewer"),str) or not review["reviewer"].strip():
        raise ValueError("MISSING_REVIEWER")
    if review.get("reviewed_date")!=today.isoformat():
        raise ValueError("STALE_REVIEW")
    rows=review.get("countries")
    if not isinstance(rows,dict) or not rows:
        raise ValueError("NO_APPROVED_ROWS")
    selected={}
    for code,verdict in rows.items():
        if code not in payload["d1"] or not isinstance(verdict,dict):
            raise ValueError("ROW_NOT_STRUCTURALLY_APPROVED")
        required=("source_content","translation_content","leader","release_authorization")
        if any(verdict.get(field)!="PASS" for field in required):
            raise ValueError("INDEPENDENT_REVIEW_INCOMPLETE")
        selected[code]=payload["d1"][code]
    return {"date":today.isoformat(),"d1":selected,
            "tr":{l:{c:payload["tr"][l][c] for c in selected} for l in qa.LANGS}}


def encrypt_bundle(payload,key):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    iv=secrets.token_bytes(12)
    aes=AESGCM(key)
    raw=json.dumps(payload,ensure_ascii=False).encode("utf-8")
    cipher=aes.encrypt(iv,raw,None)
    if aes.decrypt(iv,cipher,None)!=raw:
        raise ValueError("ENCRYPTION_READBACK_FAILED")
    return {"iv":base64.b64encode(iv).decode("ascii"),
            "c":base64.b64encode(cipher).decode("ascii"),"n":len(payload["d1"])}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("document",type=Path)
    p.add_argument("--private-dir",required=True,type=Path)
    p.add_argument("--prepare-encrypted",action="store_true")
    p.add_argument("--review",type=Path)
    p.add_argument("--key-file",type=Path)
    a=p.parse_args()
    try:
        work=private_root(a.private_dir)
        today=dt.datetime.now(KST).date()
        raw=a.document.read_text(encoding="utf-8")
        result,payload=assess(raw,work,today)
        if a.prepare_encrypted:
            if result["status"]!="HOLD_REVIEW" or not a.review or not a.key_file:
                raise ValueError("REVIEW_AND_EXISTING_KEY_REQUIRED")
            review=json.loads(a.review.read_text(encoding="utf-8"))
            approved=select_review(result,payload,review,today)
            # Do not print, export, or generate a production key.
            key=base64.b64decode(a.key_file.read_text(encoding="utf-8").strip(),validate=True)
            envelope=encrypt_bundle(approved,key)
            name="country-ready-"+result["input_sha256"][:16]+"-"+secrets.token_hex(8)+".json"
            split.atomic_json(work/name,envelope)
            result["encrypted_bundle_created"]=True
            result["status"]="ENCRYPTED_LOCAL_ONLY"
            result["approved_rows"]=len(approved["d1"])
            result["review_attestation_accepted"]=True
            result["bundle_filename"]=name
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0 if result["status"] in ("HOLD_REVIEW","ENCRYPTED_LOCAL_ONLY") else 2
    except Exception as exc:
        # Avoid leaking private paths, text, keys or source data into logs.
        print(json.dumps({"status":"BLOCKED","error_type":type(exc).__name__,"live_verified":False}))
        return 2

if __name__=="__main__":
    raise SystemExit(main())
