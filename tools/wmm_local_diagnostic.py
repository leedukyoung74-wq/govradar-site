"""Single opt-in diagnostic entrypoint. No installation, queue, writes or deployment."""
import argparse
import json
import hashlib
import re
import os
import uuid
from pathlib import Path
from datetime import datetime, timezone
from wmm_ollama_inventory import inventory
from wmm_ollama_probe import probe
from wmm_local_repair_trial import MODEL
from wmm_local_review_trial import run, REVIEWER
def diagnose(*, live=False, reader=inventory, smoke=probe, review=run):
    report={"schema":"WMM_LOCAL_DIAGNOSTIC_V1","run_id":uuid.uuid4().hex,
            "observed_at":datetime.now(timezone.utc).isoformat(),
            "mode":"OPT_IN_LOCAL_TRIAL" if live else "READ_ONLY_INVENTORY",
            "native_queue_attached":False,"production_deployed":False,
            "apply_authorized":False,"evidence_authenticated":False,
            "evaluation_models":{"coder":MODEL,"reviewer":REVIEWER},
            "commercial_approved":False,"steps":[]}
    def step(name,status,**details):
        report["steps"].append({"name":name,"status":status,**details})
    def finish(status):
        report["status"]=status
        report["completed_at"]=datetime.now(timezone.utc).isoformat()
        return report
    try:
        rows=reader(datetime.now(timezone.utc))["models"]
        names={r["id"] for r in rows}
        missing=sorted({MODEL,REVIEWER}-names)
        step("inventory","PASS" if not missing else "HOLD",listed_count=len(names),missing=missing)
        if not live:
            return finish("INVENTORY_ONLY" if not missing else "HOLD_REQUIRED_MODELS")
        if missing:
            return finish("HOLD_REQUIRED_MODELS")
        result=smoke(MODEL)
        step("coder_smoke",result["status"],evidence=result)
        if result["status"]!="LOCAL_SMOKE_PASS":
            return finish("HOLD_CODER_SMOKE")
        result=review(REVIEWER)
        step("fixture_review",result["status"],evidence=result)
        if result["status"]!="FIXTURE_REVIEW_ADVISORY_PASS":
            return finish("HOLD_FIXTURE_REVIEW")
        return finish("FIXTURE_CHAIN_ADVISORY_PASS")
    except (OSError,ValueError,KeyError,TypeError,SyntaxError) as exc:
        step("diagnostic_error","HOLD",error_type=type(exc).__name__)
        return finish("HOLD_DIAGNOSTIC_ERROR")

def save_report(result, directory):
    """Write only a unique report for this run. Never reuse a previous report."""
    run_id=result["run_id"]
    if not isinstance(run_id,str) or len(run_id)!=32 or any(c not in "0123456789abcdef" for c in run_id):
        raise ValueError("invalid run ID")
    mode=result["mode"]
    if mode not in ("OPT_IN_LOCAL_TRIAL","READ_ONLY_INVENTORY"):
        raise ValueError("invalid mode")
    prefix="WMM_AI_TRIAL_REPORT" if mode=="OPT_IN_LOCAL_TRIAL" else "WMM_AI_INVENTORY_REPORT"
    path=Path(directory)/(prefix+"_"+run_id+".json")
    tmp=path.with_suffix(".tmp")
    if path.exists():
        raise FileExistsError("report already exists")
    with tmp.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=True,indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)
    return path

PACKAGE_FILES=frozenset(("CHECK_WMM_AI.cmd","TEST_WMM_AI.cmd","README.txt",
    "tools/wmm_ollama_inventory.py","tools/wmm_ollama_probe.py",
    "tools/wmm_candidate_inspection.py","tools/wmm_local_repair_trial.py",
    "tools/wmm_fixture_oracle.py","tools/wmm_local_review_trial.py",
    "tools/wmm_local_diagnostic.py"))

def package_identity(root):
    """Check package consistency, not cryptographic publisher authenticity."""
    root=Path(root)
    manifest_path=root/"manifest.json"
    if manifest_path.is_symlink() or manifest_path.stat().st_size>64000:
        raise ValueError("invalid manifest file")
    raw=manifest_path.read_bytes()
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise ValueError("duplicate manifest key")
            result[key]=value
        return result
    manifest=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(manifest,dict) or manifest.get("schema")!="WMM_DIAGNOSTIC_PACKAGE_V1":
        raise ValueError("invalid manifest schema")
    sha=manifest.get("source_commit")
    if not isinstance(sha,str) or not re.fullmatch(r"[0-9a-f]{40}",sha):
        raise ValueError("invalid source commit")
    for key in ("installer","native_queue_attached","production_deployed"):
        if manifest.get(key) is not False:
            raise ValueError("invalid manifest flags")
    files=manifest.get("files")
    if not isinstance(files,dict) or set(files)!=PACKAGE_FILES:
        raise ValueError("invalid package file set")
    for name,expected in files.items():
        path=root/name
        if (not isinstance(expected,str) or not re.fullmatch(r"[0-9a-f]{64}",expected)
                or path.is_symlink() or (path.parent!=root and path.parent.is_symlink())
                or not path.is_file() or path.stat().st_size>256000):
            raise ValueError("invalid package file")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError("package hash mismatch")
    return {"source_commit":sha,"manifest_sha256":hashlib.sha256(raw).hexdigest(),
            "package_files_checked":len(files),"package_consistency_checked":True,
            "publisher_authenticated":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-local-trial",action="store_true")
    p.add_argument("--save-report",action="store_true",help="write unique report in package root")
    args=p.parse_args()
    root=Path(__file__).resolve().parent.parent
    if args.save_report:
        try:
            identity=package_identity(root)
        except (OSError,ValueError) as exc:
            print("HOLD_PACKAGE_INTEGRITY: "+type(exc).__name__)
            return 2
    result=diagnose(live=args.run_local_trial)
    if args.save_report:
        result["package_identity"]=identity
        try:
            path=save_report(result,root)
        except (OSError,ValueError) as exc:
            print("No new report saved: "+type(exc).__name__)
            return 2
        print("Report: "+str(path))
    else:
        print(json.dumps(result,ensure_ascii=True,indent=2))
    return 0 if result["status"] in ("INVENTORY_ONLY","FIXTURE_CHAIN_ADVISORY_PASS") else 2
if __name__=="__main__":
    raise SystemExit(main())
