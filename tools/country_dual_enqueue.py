#!/usr/bin/env python3
"""Provider-neutral country intake bridge. Offline audit by default.
Explicit enqueue requires a private authorized workstation, existing key,
independent review, existing Git auth, and a normal non-force data push.
This is not a website publisher or a source/translation verification engine.
"""
import argparse
import base64
import datetime as dt
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
import country_private_intake as intake
from country_overlay import research_day

REMOTE = "https://github.com/leedukyoung74-wq/govradar-site.git"
KST = intake.KST
LANGS = tuple(intake.qa.LANGS)

def read_json(path, cap=16_000_000):
    if path.stat().st_size > cap:
        raise ValueError("FILE_TOO_LARGE")
    return json.loads(path.read_text(encoding="utf-8"))

def private_file(path, work):
    p = Path(path).resolve(strict=True)
    if not p.is_file() or not p.is_relative_to(work):
        raise ValueError("FILE_MUST_BE_IN_PRIVATE_DIRECTORY")
    return p

def decrypt(envelope, key):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(key).decrypt(base64.b64decode(envelope["iv"], validate=True),
                              base64.b64decode(envelope["c"], validate=True), None)

def row_content(payload, code):
    return {"row": payload["d1"][code],
            "translations": {l:payload["tr"][l][code] for l in LANGS}}

def select_pending(approved, queued):
    """Newer wins; identical retry is idempotent; same-date changes held."""
    keep, status = {}, {}
    for code,row in approved["d1"].items():
        day = research_day(row, approved["date"])
        existing=[]
        for old in queued:
            if code not in old["d1"]:
                continue
            oldday=research_day(old["d1"][code],old["date"])
            existing.append((oldday,old))
        if any(d > day for d,_ in existing):
            status[code]="SKIPPED_NEWER_QUEUED"
        elif any(d == day and row_content(old,code)!=row_content(approved,code)
                 for d,old in existing):
            status[code]="HOLD_SAME_DATE_CONFLICT"
        elif any(d == day for d,_ in existing):
            status[code]="ALREADY_QUEUED"
        else:
            status[code]="READY_TO_ENQUEUE"
            keep[code]=row
    return {"date":approved["date"],"d1":keep,
            "tr":{l:{c:approved["tr"][l][c] for c in keep} for l in LANGS}},status

def git(cwd,*args):
    return subprocess.run(["git","-C",str(cwd),*args],check=True,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
        env={**os.environ,"GIT_TERMINAL_PROMPT":"0"},timeout=180).stdout.strip()

def enqueue(approved,key,work,producer):
    # Isolated clone; no changes to existing worktree or global Git config.
    # The existing vault is authenticated but never extracted or printed.
    with tempfile.TemporaryDirectory(prefix="dual-queue-",dir=work) as tmp:
        tmp=Path(tmp)
        git(tmp,"clone","--quiet","--depth","1","--single-branch","--branch","data",REMOTE,"repo")
        db=tmp/"repo"
        baseline=git(db,"rev-parse","HEAD")
        decrypt(read_json(db/"m"/"vault.json",128_000_000),key)
        directory=db/"m"/"country_ready"
        directory.mkdir(parents=True,exist_ok=True)
        queued=[]
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink():
                raise ValueError("UNSAFE_QUEUE_PATH")
            doc=json.loads(decrypt(read_json(path),key))
            if not isinstance(doc,dict) or not isinstance(doc.get("d1"),dict) or not isinstance(doc.get("tr"),dict):
                raise ValueError("UNREADABLE_EXISTING_QUEUE")
            queued.append(doc)
        pending,status=select_pending(approved,queued)
        if not pending["d1"]:
            return {"status":"NO_NEW_QUEUE_WRITE","rows":status,"live_verified":False}
        pending["saved_at"]=dt.datetime.now(KST).isoformat()
        # Producer is informational only; not a signature or review authorization.
        pending["producer"]=producer
        envelope=intake.encrypt_bundle(pending,key)
        name=dt.datetime.now(KST).strftime("%Y%m%d-%H%M%S-")+"dual-"+secrets.token_hex(8)+".json"
        relative="m/country_ready/"+name
        (directory/name).write_text(json.dumps(envelope,separators=(",",":"))+"\n",encoding="utf-8")
        git(db,"add","--",relative)
        if git(db,"diff","--cached","--name-only").splitlines()!=[relative]:
            raise ValueError("UNEXPECTED_STAGED_FILES")
        git(db,"-c","user.name=WMM dual intake","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit","-qm","Encrypted country handoff (dual intake)")
        commit=git(db,"rev-parse","HEAD")
        if git(db,"rev-parse","HEAD^")!=baseline:
            raise ValueError("BASE_CHANGED")
        # Concurrent writers are rejected; never force-push or replay blindly.
        git(db,"push","--quiet","origin","HEAD:refs/heads/data")
        for code in pending["d1"]:
            status[code]="ENCRYPTED_QUEUE_PUSHED"
        return {"status":"QUEUE_PUSHED_NOT_PUBLISHED","commit":commit,"rows":status,
                "live_verified":False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("document",type=Path)
    p.add_argument("--private-dir",required=True,type=Path)
    p.add_argument("--producer",choices=("chatgpt","claude"),required=True)
    p.add_argument("--enqueue",action="store_true")
    p.add_argument("--review",type=Path)
    p.add_argument("--key-file",type=Path)
    a=p.parse_args(argv)
    try:
        work=intake.private_root(a.private_dir)
        today=dt.datetime.now(KST).date()
        raw=private_file(a.document,work).read_text(encoding="utf-8-sig")
        report,payload=intake.assess(raw,work,today)
        if not a.enqueue:
            print(json.dumps(report,ensure_ascii=False))
            return 0 if report["status"]=="HOLD_REVIEW" else 2
        if not a.review or not a.key_file or report["status"]!="HOLD_REVIEW":
            raise ValueError("PRIVATE_REVIEW_AND_EXISTING_KEY_REQUIRED")
        approved=intake.select_review(report,payload,read_json(private_file(a.review,work)),today)
        key=base64.b64decode(private_file(a.key_file,work).read_text(encoding="utf-8").strip(),validate=True)
        result=enqueue(approved,key,work,a.producer)
        print(json.dumps(result,ensure_ascii=False))
        return 2 if any(v=="HOLD_SAME_DATE_CONFLICT" for v in result["rows"].values()) else 0
    except Exception as e:
        print(json.dumps({"status":"BLOCKED","error_type":type(e).__name__,"live_verified":False}))
        return 2

if __name__=="__main__":
    raise SystemExit(main())
