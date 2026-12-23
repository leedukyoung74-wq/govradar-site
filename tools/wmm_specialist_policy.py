#!/usr/bin/env python3
"""Offline specialist policy. Trusted runtime must authenticate every input.
No inference, remote availability probe, installation, spend or deployment.
Preferences are not license/security/quality overrides.
"""
import json
import re
from pathlib import Path

CATALOG = json.loads((Path(__file__).resolve().parents[1] /
                      "docs" / "wmm_specialist_catalog.json").read_text(encoding="utf-8"))
STAGES = CATALOG["stages"]
HEX = re.compile(r"[0-9a-f]{64}")

def sha(x):
    return isinstance(x,str) and HEX.fullmatch(x) is not None

def choose(stage, preferred, registry, tried=()):
    """At each new job or safe retry boundary, re-evaluate the preference.
    Registry eligibility is supplied by the trusted runtime, not AI output.
    No external operator is automatically invoked by this function.
    """
    if stage not in STAGES or not isinstance(registry,list):
        raise ValueError("INVALID_STAGE_OR_REGISTRY")
    order = list(dict.fromkeys(([preferred] if preferred else []) +
                              STAGES[stage]["models"]))
    def eligible(model):
        for r in registry:
            if (r.get("id") == model and stage in r.get("approved_stages",[])
                    and r.get("available") is True
                    and r.get("license_verified") is True
                    and r.get("security_verified") is True
                    and r.get("quality_verified") is True
                    and r.get("cost_verified_zero_incremental") is True
                    and r.get("runtime") == "local"
                    and r.get("cloud_disabled_verified") is True
                    and sha(r.get("digest")) and r["digest"] not in tried):
                return r
        return None
    for model in order:
        r=eligible(model)
        if r:
            return {"state":"PREFERRED" if model==preferred else "FALLBACK",
                    "model":model,"digest":r["digest"],
                    "preferred":preferred,"recheck_preference_next_boundary":True,
                    "paid_call_allowed":False,"publish_allowed":False}
    return {"state":"WAIT_AVAILABLE_REVIEWER","preferred":preferred,
            "recheck_preference_next_boundary":True,
            "paid_call_allowed":False,"publish_allowed":False}

def release_gate(artifact_sha256, reports, required_stages):
    """No weighted average. Every applicable specialist check must pass.
    Required stages come from trusted task policy; security always required.
    Reports must bind to exact output and evidence; assertions are not verified
    by this offline function. A candidate pass is not permission to publish.
    """
    if not sha(artifact_sha256) or not isinstance(reports,dict) or not isinstance(required_stages,list):
        raise ValueError("INVALID_EVIDENCE")
    required=set(required_stages)
    if not required or not required.issubset(STAGES) or "security" not in required:
        raise ValueError("INVALID_REQUIRED_STAGES")
    holds={}
    for s in sorted(required):
        r=reports.get(s,{})
        if not isinstance(r,dict) or r.get("artifact_sha256")!=artifact_sha256 or not sha(r.get("evidence_sha256")) or r.get("independent_review") is not True:
            holds[s]="HOLD_EVIDENCE"
            continue
        checks=r.get("checks")
        if r.get("critical_error") is not False:
            holds[s]="HOLD_CRITICAL"
        elif not isinstance(checks,dict) or any(checks.get(k)!="PASS" for k in STAGES[s]["checks"]):
            holds[s]="HOLD_REQUIRED_CHECK"
    return {"state":"HOLD" if holds else "SPECIALIST_CANDIDATE_PASS",
            "holds":holds,"paid_call_allowed":False,"publish_allowed":False}
