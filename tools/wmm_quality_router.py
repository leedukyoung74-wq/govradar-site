#!/usr/bin/env python3
"""Offline WMM model selection and quality decision core. No model/API calls.
Inputs must originate from trusted inventory, benchmark and QA processes.
A PASS is a candidate selection, never authority to publish or spend.
"""
import argparse
import json
import re
from pathlib import Path

TASKS = {
    "classification": ("schema", "label_accuracy"),
    "summary": ("schema", "source_grounding", "numbers_dates"),
    "translation": ("schema", "meaning", "numbers_dates", "terminology", "language"),
    "research": ("source_grounding", "numbers_dates", "freshness", "leader"),
    "business": ("source_grounding", "numbers_dates", "assumptions", "feasibility"),
    "code": ("tests", "security", "regression"),
    "design": ("requirements", "layout", "accessibility"),
}
HIGH_RISK = {"research", "business", "code"}
HEX = re.compile(r"[0-9a-f]{64}")
LANGS = {"ko","en","es","fr","ar","vi","id"}
MIN_SAMPLE = 30
MIN_SCORE = 95  # provisional policy threshold; not a measured accuracy claim

def sha(x):
    return isinstance(x,str) and HEX.fullmatch(x) is not None

def score(x):
    return type(x) is int and 0 <= x <= 100

def route(task, language, inventory, benchmarks, available_ram_mib, tried=()):
    """Only preapproved, installed local models with version-bound benchmark evidence."""
    if task not in TASKS or language not in LANGS or type(available_ram_mib) is not int or available_ram_mib < 0:
        raise ValueError("INVALID_TASK_OR_HARDWARE")
    qualified=[]
    for m in inventory:
        if (m.get("runtime") != "ollama_local" or m.get("installed") is not True
                or m.get("cloud_disabled_verified") is not True
                or m.get("license_reviewed") is not True
                or m.get("enabled") is not True or not sha(m.get("digest"))
                or m["digest"] in tried):
            continue
        ram=m.get("peak_ram_mib")
        if type(ram) is not int or ram <= 0 or ram > available_ram_mib:
            continue
        for b in benchmarks:
            if (b.get("digest") != m["digest"] or b.get("task") != task
                    or b.get("language") != language or b.get("reviewed") is not True
                    or not sha(b.get("benchmark_sha256"))
                    or type(b.get("sample_count")) is not int or b["sample_count"] < MIN_SAMPLE
                    or b.get("critical_errors") != 0 or type(b.get("critical_errors")) is not int
                    or not score(b.get("score")) or b["score"] < MIN_SCORE
                    or type(b.get("p95_ms")) is not int or b["p95_ms"] <= 0):
                continue
            qualified.append((b["score"],b["p95_ms"],ram,m["digest"],m.get("name","")))
    if not qualified:
        return {"state":"WAIT_AVAILABLE_REVIEWER","paid_call_allowed":False,"publish_allowed":False}
    best=sorted(qualified,key=lambda r:(-r[0],r[1],r[2],r[3]))[0]
    return {"state":"LOCAL_CANDIDATE","digest":best[3],"model":best[4],
            "benchmark_score":best[0],"paid_call_allowed":False,"publish_allowed":False}

def gate(task, artifact_sha256, report, attempts, max_attempts=2):
    """Quality decision on exact output bytes. Scores are external QA assertions,
    not produced/verified by this function. Risky results always require review."""
    if task not in TASKS or not sha(artifact_sha256) or type(attempts) is not int or not 0 <= attempts <= max_attempts:
        raise ValueError("INVALID_GATE_INPUT")
    def out(state):
        return {"state":state,"paid_call_allowed":False,"publish_allowed":False}
    if report.get("artifact_sha256") != artifact_sha256 or not sha(report.get("evidence_sha256")):
        return out("HOLD_EVIDENCE")
    if report.get("critical_error") is not False:
        return out("HOLD_CRITICAL_ERROR")
    checks=report.get("checks")
    if not isinstance(checks,dict) or any(checks.get(k) not in ("PASS","FAIL") for k in TASKS[task]):
        return out("HOLD_EVIDENCE")
    if any(checks[k]!="PASS" for k in TASKS[task]) or not score(report.get("score")) or report["score"] < MIN_SCORE:
        return out("RETRY_LOCAL" if attempts < max_attempts else "WAIT_AVAILABLE_REVIEWER")
    if report.get("independent_qa") is not True or task in HIGH_RISK:
        return out("WAIT_INDEPENDENT_REVIEW")
    return out("CANDIDATE_QA_PASS")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("route","gate"))
    p.add_argument("input",type=Path)
    a=p.parse_args()
    try:
        if a.input.stat().st_size>2_000_000:
            raise ValueError("INPUT_SIZE")
        d=json.loads(a.input.read_text(encoding="utf-8"))
        result=route(**d) if a.mode=="route" else gate(**d)
        print(json.dumps(result,ensure_ascii=False))
        return 0
    except (ValueError,TypeError,KeyError,OSError,AttributeError):
        print(json.dumps({"state":"HOLD_INVALID_INPUT","paid_call_allowed":False,"publish_allowed":False}))
        return 2

if __name__=="__main__":
    raise SystemExit(main())
