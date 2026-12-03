#!/usr/bin/env python3
"""Create a privacy-minimized WMM LOCAL pilot receipt, never a remote attestation.

Read only existing Git/report evidence. No network, publication or installer.
The reported AI model identity remains self-reported, not signed proof.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

TASK_ID = "GH-000487"
OUTPUT_NAME = "WMM_FIRST_PILOT_RECEIPT.json"


def bounded_json(path: Path, max_bytes: int) -> dict:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > max_bytes:
        raise ValueError("FILE_MISSING_UNSAFE_OR_OVERSIZED")
    # Windows PowerShell 5.1 Set-Content -Encoding UTF8 writes a BOM.
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(obj, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return obj


def audit_local_git(engine: Path, repo: Path, state: Path) -> dict:
    if not engine.is_file() or engine.is_symlink():
        raise ValueError("ENGINE_NOT_FOUND_OR_SYMLINK")
    if not repo.is_dir() or not (repo / ".git").exists():
        raise ValueError("GIT_REPO_NOT_FOUND")
    proc = subprocess.run(
        [sys.executable, str(engine), "audit", "--repo", str(repo),
         "--state", str(state), "--task-id", TASK_ID],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, timeout=60,
        env={key: value for key, value in os.environ.items()
             if not key.upper().startswith(("GITHUB_", "GH_", "OPENAI_", "ANTHROPIC_"))},
    )
    if proc.returncode != 0:
        raise ValueError("GIT_AUDIT_NONZERO")
    result = json.loads(proc.stdout)
    if (not isinstance(result, dict) or result.get("verified") != 1
            or result.get("held") != 0 or not isinstance(result.get("results"), list)
            or len(result["results"]) != 1):
        raise ValueError("GIT_AUDIT_NOT_VERIFIED")
    item = result["results"][0]
    if (not isinstance(item, dict) or item.get("task") != TASK_ID
            or item.get("result") != "LOCAL_COMMIT_VERIFIED"):
        raise ValueError("GIT_AUDIT_RESULT_INVALID")
    return item


def create_receipt(state: Path, engine: Path, utc_now=None) -> dict:
    current = (utc_now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds")
    receipt = {
        "schema": "WMM_LOCAL_PILOT_RECEIPT_V1",
        "task": TASK_ID,
        "captured_at_utc": current,
        "observed_host_is_windows": os.name == "nt",
        "status": "HOLD_NO_VERIFIABLE_PILOT",
        "local_git_commit_audit": False,
        "both_model_calls_recorded": False,
        "two_model_probe_recorded": False,
        "model_identity_cryptographically_attested": False,
        "publisher_identity_verified": False,
        "native_turnkey_queue_attached": False,
        "remote_pushed": False,
        "production_deployed": False,
        "contains_source_or_diff": False,
        "evidence_caveat": "Local self-reported evidence, not independent remote attestation",
    }
    try:
        report_path = state / "reports" / (TASK_ID + ".json")
        report = bounded_json(report_path, 100_000)
        if (report.get("task") != TASK_ID
                or report.get("status") not in ("LOCAL_REVIEWED_TESTED", "LOCAL_REVIEWED_STATIC_ONLY")
                or report.get("model_backend") != "ollama_local"
                or report.get("coder_model_called") is not True
                or report.get("reviewer_model_called") is not True
                or report.get("remote_pushed") is not False
                or report.get("production_published") is not False):
            raise ValueError("PILOT_SUCCESS_REPORT_REQUIRED")
        coder, reviewer = report.get("coder_model"), report.get("reviewer_model")
        version = report.get("engine_version")
        if (not all(isinstance(v, str) and v and len(v) < 120
                    for v in (coder, reviewer, version)) or coder == reviewer):
            raise ValueError("TWO_DISTINCT_MODELS_REQUIRED")
        receipt["both_model_calls_recorded"] = True
        receipt["model_names_reported"] = {"coder": coder, "reviewer": reviewer}
        receipt["engine_version_reported"] = version
        receipt["report_sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()

        probe = bounded_json(state / "local_model_probe.json", 20_000)
        values = probe.get("results")
        if (probe.get("engine") != version or probe.get("local_inference_only") is not True
                or not isinstance(values, list) or len(values) != 2
                or {r.get("model") for r in values if isinstance(r, dict)} != {coder, reviewer}
                or not all(isinstance(r, dict) and r.get("inference_ok") is True for r in values)):
            raise ValueError("MODEL_PROBE_INCOMPLETE_OR_WRONG_VERSION")
        receipt["two_model_probe_recorded"] = True

        config = bounded_json(state / "pc-config.json", 5_000)
        raw_repo = config.get("repo")
        if not isinstance(raw_repo, str) or not raw_repo:
            raise ValueError("REPO_CONFIG_MISSING")
        verified = audit_local_git(engine, Path(raw_repo).expanduser().resolve(), state)
        if (verified.get("model_backend_reported_not_attested") != "ollama_local"
                or verified.get("commit") != report.get("commit")
                or verified.get("code_review_recorded") is not True):
            raise ValueError("AUDIT_REPORT_CROSSCHECK_FAILED")
        receipt["local_git_commit_audit"] = True
        receipt["commit_sha"] = verified["commit"]
        receipt["test_level"] = verified.get("test_level")
        receipt["status"] = "LOCAL_PILOT_RECEIPT_READY_UNATTESTED"
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        receipt["status"] = "HOLD_NO_VERIFIABLE_PILOT"
        receipt["hold_reason_code"] = (str(exc) if isinstance(exc, ValueError)
                                       else type(exc).__name__)[:90]
    return receipt


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--state", type=Path, default=Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "WMM" / "LocalAutoCoder")
    p.add_argument("--engine", type=Path, default=Path(__file__).parent / "wmm_local_autocoder.py")
    args = p.parse_args(argv)
    state = args.state.resolve()
    receipt = create_receipt(state, args.engine.resolve())
    output = state / "exports" / OUTPUT_NAME
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps(receipt, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, output)
    print(json.dumps({"status": receipt["status"], "receipt_path": str(output)}, ensure_ascii=False))
    return 0 if receipt["status"] == "LOCAL_PILOT_RECEIPT_READY_UNATTESTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
