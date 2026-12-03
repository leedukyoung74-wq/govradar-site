"""Read-only diagnostic receipt gate. Never authenticates or executes reports."""
import re
import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta, timezone
from wmm_local_repair_trial import MODEL
from wmm_local_diagnostic import REVIEWER
from wmm_fixture_oracle import CASES

def _hex(value,n):
    return isinstance(value,str) and re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is not None

def _timestamp(value):
    if not isinstance(value,str):
        raise ValueError("invalid timestamp")
    t=datetime.fromisoformat(value.replace("Z","+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("missing timezone")
    return t

def inspect_report(report, *, expected_commit, expected_manifest_sha256, now, seen_run_ids=()):
    """Expected identifiers must come from a separately verified CI artifact.
    expected_commit is the tested checkout SHA in the manifest, not necessarily the PR head.
    seen_run_ids comes from the existing authoritative ledger; no persistence here.
    """
    if not _hex(expected_commit,40) or not _hex(expected_manifest_sha256,64):
        raise ValueError("invalid trusted reference")
    if not isinstance(now,datetime) or now.tzinfo is None:
        raise ValueError("invalid clock")
    if not isinstance(report,dict) or report.get("schema")!="WMM_LOCAL_DIAGNOSTIC_V1":
        raise ValueError("invalid report")
    rid=report.get("run_id")
    if not _hex(rid,32):
        raise ValueError("invalid run id")
    out={"run_id":rid,"native_queue_attached":False,"execution_requested":False,
         "evidence_authenticated":False,"apply_authorized":False,"production_deployed":False}
    def finish(status):
        return {**out,"status":status}
    if not isinstance(seen_run_ids,(list,tuple,set,frozenset)) or any(not _hex(x,32) for x in seen_run_ids):
        raise ValueError("invalid replay inventory")
    if rid in seen_run_ids:
        return finish("HOLD_REPLAY")
    for key in ("native_queue_attached","production_deployed","apply_authorized","evidence_authenticated"):
        if report.get(key) is not False:
            return finish("HOLD_UNSUPPORTED_AUTHORITY_CLAIM")
    if report.get("evaluation_models")!={"coder":MODEL,"reviewer":REVIEWER} or report.get("commercial_approved") is not False:
        return finish("HOLD_EVALUATION_PROFILE")
    p=report.get("package_identity")
    if (not isinstance(p,dict) or p.get("source_commit")!=expected_commit
            or p.get("manifest_sha256")!=expected_manifest_sha256
            or p.get("package_consistency_checked") is not True
            or p.get("publisher_authenticated") is not False
            or type(p.get("package_files_checked")) is not int or p["package_files_checked"]!=10):
        return finish("HOLD_PACKAGE_IDENTITY")
    start,end=_timestamp(report.get("observed_at")),_timestamp(report.get("completed_at"))
    if not start<=end<=now or now-end>timedelta(hours=72) or end-start>timedelta(minutes=30):
        return finish("HOLD_TIME_WINDOW")
    steps=report.get("steps")
    if not isinstance(steps,list) or not steps or any(not isinstance(s,dict) for s in steps):
        return finish("HOLD_STEP_EVIDENCE")
    mode=report.get("mode")
    if mode not in ("READ_ONLY_INVENTORY","OPT_IN_LOCAL_TRIAL"):
        return finish("HOLD_MODE")
    status=report.get("status")
    if isinstance(status,str) and status.startswith("HOLD_"):
        return finish("DIAGNOSTIC_HOLD_RECORDED")
    if mode=="READ_ONLY_INVENTORY":
        return finish("INVENTORY_RECEIPT_ONLY" if status=="INVENTORY_ONLY" and
                      len(steps)==1 and steps[0].get("name")=="inventory" and
                      steps[0].get("status")=="PASS" and steps[0].get("missing")==[]
                      else "HOLD_STEP_EVIDENCE")
    if status!="FIXTURE_CHAIN_ADVISORY_PASS" or [(s.get("name"),s.get("status")) for s in steps]!=[
            ("inventory","PASS"),("coder_smoke","LOCAL_SMOKE_PASS"),("fixture_review","FIXTURE_REVIEW_ADVISORY_PASS")]:
        return finish("HOLD_STEP_EVIDENCE")
    s=steps[1].get("evidence")
    v=steps[2].get("evidence")
    if steps[0].get("missing")!=[] or not isinstance(s,dict) or not isinstance(v,dict):
        return finish("HOLD_STEP_EVIDENCE")
    if (s.get("status")!="LOCAL_SMOKE_PASS" or s.get("model")!=MODEL or s.get("actual_call") is not True
            or not _hex(s.get("response_sha256"),64) or not _hex(s.get("model_digest"),64)
            or s.get("benchmark_verified") is not False or v.get("status")!="FIXTURE_REVIEW_ADVISORY_PASS"
            or v.get("coder")!=MODEL or v.get("reviewer")!=REVIEWER
            or v.get("review_returned") is not True or v.get("coder_digest")!=s["model_digest"]
            or not _hex(v.get("reviewer_digest"),64) or v["reviewer_digest"]==v["coder_digest"]
            or not _hex(v.get("candidate_sha256"),64) or not _hex(v.get("review_sha256"),64)
            or v.get("independent_review_verified") is not False or v.get("evidence_authenticated") is not False):
        return finish("HOLD_STEP_EVIDENCE")
    outer=v.get("oracle")
    inner=outer.get("oracle") if isinstance(outer,dict) else None
    review=v.get("review")
    if (not isinstance(inner,dict) or inner.get("status")!="FIXTURE_ORACLE_PASS"
            or inner.get("candidate_sha256")!=v["candidate_sha256"]
            or type(inner.get("cases_passed")) is not int or inner["cases_passed"]!=7
            or type(inner.get("cases_total")) is not int or inner["cases_total"]!=7
            or inner.get("generated_code_executed") is not False
            or not isinstance(review,dict) or review.get("verdict")!="PASS"):
        return finish("HOLD_STEP_EVIDENCE")
    if (set(review)!={"verdict","reason"} or not isinstance(review.get("reason"),str)
            or not review["reason"].strip() or len(review["reason"])>2000):
        return finish("HOLD_STEP_EVIDENCE")
    actual_review_hash=hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest()
    if actual_review_hash!=v["review_sha256"]:
        return finish("HOLD_STEP_EVIDENCE")
    cases=inner.get("cases")
    if not isinstance(cases,list) or len(cases)!=len(CASES):
        return finish("HOLD_STEP_EVIDENCE")
    for case,(a,b) in zip(cases,CASES):
        if (not isinstance(case,dict) or any(type(case.get(k)) is not int for k in ("a","b","actual","expected"))
                or (case["a"],case["b"],case["actual"],case["expected"])!=(a,b,a+b,a+b)
                or case.get("pass") is not True):
            return finish("HOLD_STEP_EVIDENCE")
    return finish("ADVISORY_RECEIPT_ONLY_AUTHENTICATION_REQUIRED")

def read_report(path):
    with Path(path).open("rb") as f:
        raw=f.read(256001)
    if not raw or len(raw)>256000:
        raise ValueError("invalid report size")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",required=True)
    p.add_argument("--expected-checkout",required=True)
    p.add_argument("--expected-manifest-sha256",required=True)
    p.add_argument("--seen-run-id",action="append",default=[])
    a=p.parse_args()
    try:
        result=inspect_report(read_report(a.report),expected_commit=a.expected_checkout,
            expected_manifest_sha256=a.expected_manifest_sha256,now=datetime.now(timezone.utc),
            seen_run_ids=a.seen_run_id)
        print(json.dumps(result,ensure_ascii=True))
        raise SystemExit(0 if result["status"] in ("INVENTORY_RECEIPT_ONLY","ADVISORY_RECEIPT_ONLY_AUTHENTICATION_REQUIRED") else 2)
    except (OSError,ValueError,TypeError,OverflowError) as exc:
        print(json.dumps({"status":"HOLD_RECEIPT_ERROR","error_type":type(exc).__name__,
                          "execution_requested":False,"evidence_authenticated":False,"apply_authorized":False}))
        raise SystemExit(2)

