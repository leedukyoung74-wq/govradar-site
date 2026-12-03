"""Opt-in official registry manifest comparison; no model pulls or generation.

A manifest match is not a signature, blob integrity check or license approval.
Only legacy single Docker v2 manifests are supported. Other formats HOLD.
"""
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.request import Request, build_opener, ProxyHandler
from wmm_ollama_inventory import inventory, NoRedirect

ROOT="https://registry.ollama.ai/v2/library/"
TAGS={"qwen2.5-coder:1.5b":"qwen2.5-coder/manifests/1.5b",
      "granite3.3:2b":"granite3.3/manifests/2b"}
MEDIA="application/vnd.docker.distribution.manifest.v2+json"
MAX_BYTES=262144
SHA=re.compile(r"sha256:[0-9a-f]{64}")

def fetch_manifest(model):
    if model not in TAGS:
        raise ValueError("unknown evaluation tag")
    req=Request(ROOT+TAGS[model],headers={"Accept":MEDIA,"Accept-Encoding":"identity",
                                         "User-Agent":"WMM-ManifestReview/1"})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=15) as response:
        if response.status!=200:
            raise ValueError("registry status")
        raw=response.read(MAX_BYTES+1)
        header=response.headers.get("Docker-Content-Digest")
    return raw,header

def parse_manifest(raw, header=None):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BYTES:
        raise ValueError("invalid manifest size")
    computed=hashlib.sha256(raw).hexdigest()
    if header is not None and header!="sha256:"+computed:
        raise ValueError("registry digest header mismatch")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("duplicate manifest key")
            out[k]=v
        return out
    m=json.loads(raw,object_pairs_hook=unique)
    if (not isinstance(m,dict) or type(m.get("schemaVersion")) is not int
            or m["schemaVersion"]!=2 or m.get("mediaType")!=MEDIA
            or "manifests" in m):
        raise ValueError("unsupported manifest format")
    layers=m.get("layers")
    if not isinstance(layers,list) or not 1<=len(layers)<=100:
        raise ValueError("invalid layers")
    def descriptor(row):
        if (not isinstance(row,dict) or not isinstance(row.get("digest"),str)
                or not SHA.fullmatch(row["digest"]) or type(row.get("size")) is not int
                or row["size"]<=0 or not isinstance(row.get("mediaType"),str)
                or not row["mediaType"] or row.get("urls")):
            raise ValueError("invalid descriptor")
    for row in [m.get("config"),*layers]:
        descriptor(row)
    if sum(x["mediaType"]=="application/vnd.ollama.image.model" for x in layers)!=1:
        raise ValueError("unsupported model layer count")
    return {"manifest_sha256":computed,"layer_count":len(layers),
            "registry_header_present":header is not None}

def compare(model, *, reader=inventory, fetch=fetch_manifest):
    if not isinstance(model,str) or model not in TAGS:
        raise ValueError("unknown evaluation tag")
    def current():
        rows=reader(datetime.now(timezone.utc))["models"]
        matches=[x for x in rows if x.get("id")==model]
        if len(matches)!=1:
            raise ValueError("model unavailable")
        row=matches[0]
        if row.get("remote_indicated") is not False or not isinstance(row.get("model_digest"),str) or not SHA.fullmatch("sha256:"+row["model_digest"]):
            raise ValueError("local identity unavailable")
        return row["model_digest"]
    before=current()
    raw,header=fetch(model)
    info=parse_manifest(raw,header)
    after=current()
    status=("HOLD_LOCAL_MODEL_CHANGED" if before!=after else
            "REGISTRY_MANIFEST_MATCH_ONLY" if before==info["manifest_sha256"] else "HOLD_REGISTRY_MANIFEST_MISMATCH")
    return {"status":status,"model":model,"local_manifest_sha256":before,
            "registry_url":ROOT+TAGS[model],"observed_at":datetime.now(timezone.utc).isoformat(),
            **info,"publisher_signature_verified":False,"model_blobs_verified":False,
            "commercial_approved":False,"execution_requested":False,"native_queue_attached":False}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=sorted(TAGS),required=True)
    p.add_argument("--check-public-registry",action="store_true",required=True)
    args=p.parse_args()
    try:
        out=compare(args.model)
        print(json.dumps(out,ensure_ascii=True))
        raise SystemExit(0 if out["status"]=="REGISTRY_MANIFEST_MATCH_ONLY" else 2)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print(json.dumps({"status":"HOLD_REGISTRY_CHECK_ERROR","error_type":type(exc).__name__,
                          "commercial_approved":False,"execution_requested":False}))
        raise SystemExit(2)
