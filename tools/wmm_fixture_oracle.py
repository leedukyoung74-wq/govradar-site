"""Fixed-fixture behavioral oracle without executing untrusted Python.

Not a general Python sandbox. Only a single two-argument addition expression
is supported; all other syntax is rejected before arithmetic is evaluated.
"""
import ast
from wmm_candidate_inspection import digest, inspect_candidate
from wmm_local_repair_trial import BASELINE, PATH, MODEL, trial

CASES=((0,0),(2,3),(-4,2),(7,-9),(-3,-5),(10**18,1),(1,-1))
MAX_SOURCE=4096

def evaluate_add_fixture(source):
    if not isinstance(source,str) or len(source.encode("utf-8"))>MAX_SOURCE:
        raise ValueError("invalid fixture source")
    tree=ast.parse(source)
    expected=ast.parse("def add(a, b):\n    return a + b\n")
    reversed_args=ast.parse("def add(a, b):\n    return b + a\n")
    normalized=ast.dump(tree,include_attributes=False)
    supported=normalized in {ast.dump(expected,include_attributes=False),
                             ast.dump(reversed_args,include_attributes=False)}
    if not supported:
        return {"status":"HOLD_UNSUPPORTED_FIXTURE_AST","cases_passed":0,
                "cases_total":len(CASES),"candidate_sha256":digest(source),
                "generated_code_executed":False,"general_behavior_verified":False}
    # Interpret only the two already matched AST shapes using trusted arithmetic.
    expr=tree.body[0].body[0].value
    results=[]
    for a,b in CASES:
        values={"a":a,"b":b}
        actual=values[expr.left.id]+values[expr.right.id]
        results.append({"a":a,"b":b,"actual":actual,"expected":a+b,"pass":actual==a+b})
    passed=sum(x["pass"] for x in results)
    return {"status":"FIXTURE_ORACLE_PASS" if passed==len(CASES) else "HOLD_FIXTURE_ORACLE_FAILED",
            "cases_passed":passed,"cases_total":len(CASES),"cases":results,
            "candidate_sha256":digest(source),"generated_code_executed":False,
            "general_behavior_verified":False}

def evaluate_trial(result):
    """Bind the oracle to the exact inspected candidate, not a detached score."""
    if not isinstance(result,dict) or result.get("fixture_only") is not True or result.get("model")!=MODEL:
        raise ValueError("wrong trial identity")
    base={"apply_authorized":False,"native_queue_attached":False,
          "independent_review_verified":False,"evidence_authenticated":False,
          "production_deployed":False,"generated_code_executed":False}
    if result.get("status")!="STATIC_CANDIDATE_INSPECTED":
        return {**base,"status":"HOLD_TRIAL_NOT_INSPECTED"}
    if result.get("baseline")!=BASELINE:
        raise ValueError("wrong fixture baseline")
    candidate=result.get("candidate")
    if not isinstance(candidate,str):
        raise ValueError("missing candidate")
    inspection=result.get("inspection")
    if not isinstance(inspection,dict) or inspection.get("path")!=PATH or inspection.get("baseline_sha256")!=digest(BASELINE) or inspection.get("candidate_sha256")!=digest(candidate) or inspection.get("status")!="STATIC_CANDIDATE_INSPECTED":
        raise ValueError("inspection hash or scope mismatch")
    recomputed=inspect_candidate(PATH,BASELINE,candidate,allowed_paths=[PATH],
                                 expected_baseline_sha256=digest(BASELINE))
    if inspection!=recomputed or recomputed["status"]!="STATIC_CANDIDATE_INSPECTED":
        raise ValueError("inspection evidence mismatch")
    oracle=evaluate_add_fixture(candidate)
    return {**base,"status":oracle["status"],"oracle":oracle,
            "next_gate":"INDEPENDENT_REVIEW_REQUIRED"}

def run(*, trial_runner=trial):
    return evaluate_trial(trial_runner())

if __name__=="__main__":
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-local-fixture-oracle",action="store_true",required=True)
    p.parse_args()
    try:
        result=run()
        print(json.dumps(result,ensure_ascii=False))
        raise SystemExit(0 if result["status"]=="FIXTURE_ORACLE_PASS" else 2)
    except (OSError,ValueError,SyntaxError,KeyError,TypeError) as exc:
        print(json.dumps({"status":"HOLD_ORACLE_ERROR","error_type":type(exc).__name__,
                          "apply_authorized":False}))
        raise SystemExit(2)
