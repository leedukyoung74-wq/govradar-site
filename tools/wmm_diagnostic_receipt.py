"""Read-only diagnostic receipt gate. Never authenticates or executes reports."""
import re
from datetime import datetime, timedelta
from wmm_local_repair_trial import MODEL
from wmm_local_diagnostic import REVIEWER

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
    if rid in seen_run_ids:
        return finish("HOLD_REPLAY")
    for key in ("native_queue_attached","production_deployed","apply_authorized","evidence_authenticated"):
        if report.get(key) is not False:
            return finish("HOLD_UNSUPPORTED_AUTHORITY_CLAIM")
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
    if not isinstance(s,dict) or not isinstance(v,dict):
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
    return finish("ADVISORY_RECEIPT_ONLY_AUTHENTICATION_REQUIRED")
