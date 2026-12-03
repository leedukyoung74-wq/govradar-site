"""Single opt-in diagnostic entrypoint. No installation, queue, writes or deployment."""
import argparse
import json
from datetime import datetime, timezone
from wmm_ollama_inventory import inventory
from wmm_ollama_probe import probe
from wmm_local_repair_trial import MODEL
from wmm_local_review_trial import run

REVIEWER="llama3.2:3b"
def diagnose(*, live=False, reader=inventory, smoke=probe, review=run):
    report={"schema":"WMM_LOCAL_DIAGNOSTIC_V1","observed_at":datetime.now(timezone.utc).isoformat(),
            "mode":"OPT_IN_LOCAL_TRIAL" if live else "READ_ONLY_INVENTORY",
            "native_queue_attached":False,"production_deployed":False,
            "apply_authorized":False,"evidence_authenticated":False,
            "steps":[]}
    def step(name,status,**details):
        report["steps"].append({"name":name,"status":status,**details})
    def finish(status):
        report["status"]=status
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

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-local-trial",action="store_true")
    args=p.parse_args()
    result=diagnose(live=args.run_local_trial)
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return 0 if result["status"] in ("INVENTORY_ONLY","FIXTURE_CHAIN_ADVISORY_PASS") else 2
if __name__=="__main__":
    raise SystemExit(main())
