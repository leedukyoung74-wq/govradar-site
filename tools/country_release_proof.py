#!/usr/bin/env python3
"""Compare a privately generated, approved public staging build against a public
snapshot. This does NOT make HTTP requests, deploy, or read private exports.
Compare exact bytes, not just date strings or existence. Publication snapshot
match is not a live browser/network check or original-source validation.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

LANGS=("ko","en","es","fr","ar","vi","id")
ISO=re.compile(r"[A-Z]{2}(?:-[A-Z0-9]{2,6})?")
SLUG=re.compile(r"[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def files_for(code, slug):
    if not ISO.fullmatch(code) or not SLUG.fullmatch(slug):
        raise ValueError("invalid country identifier or slug")
    return [f"data/c/{code}.json"] + [f"{lang}/{slug}/index.html" for lang in LANGS]


def digest(root, relative):
    root=Path(root).resolve()
    path=(root/PurePosixPath(relative)).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def catalogue(root):
    out={}
    for filename,count,key,pattern in (("countries.json",193,"iso",r"[A-Z]{2}"),
                                      ("regions.json",23,"code",r"[A-Z]{2}-[A-Z0-9]{2,6}")):
        rows=read_json(Path(root)/"data"/filename)
        if not isinstance(rows,list) or len(rows)!=count:
            raise ValueError("incomplete catalogue")
        for row in rows:
            code=row[key]; slug=row["slug"]
            if not isinstance(code,str) or not re.fullmatch(pattern,code) or code in out:
                raise ValueError("invalid/duplicate catalogue code")
            files_for(code,slug)
            out[code]=slug
    if len(set(out.values())) != len(out):
        raise ValueError("duplicate country slugs")
    return out


def manifest(staging, codes, build_id):
    if not isinstance(build_id,str) or not re.fullmatch(r"[0-9a-f]{40}",build_id):
        raise ValueError("require exact source commit ID")
    cat=catalogue(staging)
    if not codes or len(codes)!=len(set(codes)) or any(c not in cat for c in codes):
        raise ValueError("invalid or duplicate target countries")
    rows={}
    for code in codes:
        paths=files_for(code,cat[code])
        hashes={p:digest(staging,p) for p in paths}
        if not all(hashes.values()):
            raise ValueError("incomplete staging output: "+code)
        data=read_json(Path(staging)/paths[0])
        day=data.get("updated")
        if data.get("iso")!=code or not isinstance(day,str) or dt.date.fromisoformat(day).isoformat()!=day:
            raise ValueError("invalid staged country date or ID")
        rows[code]={"slug":cat[code],"updated":day,"hashes":hashes}
    return {"schema":1,"build_id":build_id,"countries":rows}


def compare(expected, snapshot):
    cat=catalogue(snapshot)
    if expected.get("schema")!=1 or not re.fullmatch(r"[0-9a-f]{40}",str(expected.get("build_id",""))):
        raise ValueError("invalid manifest")
    rows=expected.get("countries")
    if not isinstance(rows,dict) or not rows:
        raise ValueError("no target countries")
    output={}
    for code,row in rows.items():
        if code not in cat or cat[code]!=row.get("slug"):
            output[code]={"status":"CATALOGUE_MISMATCH","errors":["slug or membership changed"]}
            continue
        paths=files_for(code,cat[code])
        hashes=row.get("hashes",{})
        if set(hashes)!=set(paths) or any(not isinstance(h,str) or not re.fullmatch(r"[0-9a-f]{64}",h) for h in hashes.values()):
            raise ValueError("invalid expected hashes")
        errors=[]
        for path in paths:
            actual=digest(snapshot,path)
            if actual is None: errors.append("MISSING:"+path)
            elif actual!=hashes[path]: errors.append("HASH_MISMATCH:"+path)
        output[code]={"status":"SNAPSHOT_MATCH" if not errors else "SNAPSHOT_MISMATCH",
                      "matched_files":len(paths)-len(errors),"expected_files":len(paths),"errors":errors}
    return {"scope":"OFFLINE_PUBLIC_SNAPSHOT_ONLY", "build_id":expected["build_id"],
            "passed":all(x["status"]=="SNAPSHOT_MATCH" for x in output.values()),
            "live_http_verified":False,"source_content_verified":False,"countries":output}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    m=sub.add_parser("manifest");m.add_argument("staging",type=Path);m.add_argument("--codes",nargs="+",required=True);m.add_argument("--build-id",required=True)
    c=sub.add_parser("compare");c.add_argument("manifest",type=Path);c.add_argument("snapshot",type=Path)
    a=p.parse_args()
    result=manifest(a.staging,a.codes,a.build_id) if a.command=="manifest" else compare(read_json(a.manifest),a.snapshot)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result.get("passed",True) else 1

if __name__=="__main__":
    raise SystemExit(main())
