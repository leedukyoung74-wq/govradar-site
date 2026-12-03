"""Build a diagnostic-only ZIP from an explicit source revision. No install or deploy."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import zipfile

MODULES=("wmm_ollama_inventory.py","wmm_ollama_probe.py",
         "wmm_candidate_inspection.py","wmm_local_repair_trial.py",
         "wmm_fixture_oracle.py","wmm_local_review_trial.py","wmm_local_diagnostic.py")
README="""WMM LOCAL AI DIAGNOSTIC (not TURNKEY installer)
1. Extract the complete ZIP to a new folder.
2. Run CHECK_WMM_AI.cmd for read-only local inventory.
3. Run TEST_WMM_AI.cmd only if you want the fixed synthetic AI test.
Requires Python 3.10+ and existing Ollama. No models are downloaded.
Evaluation candidates: qwen2.5-coder:1.5b and granite3.3:2b.
Old research-license models are not used by this revision.
Before generation, the diagnostic checks local model family, GGUF format,\nApache license text and reported remote indicators. Missing metadata blocks the trial.\nLocal digest provenance, actual offline operation, license compliance and performance remain unverified.\nFor offline operation, independently verify Ollama server cloud settings; see https://docs.ollama.com/faq.
This package is not approval for commercial operation.
Both commands save a new, uniquely named JSON report in the extraction folder.\nThe report path is printed only after successful write.
The report is local, not uploaded. Share it manually for verification.
Do not interpret advisory PASS as native queue activation or general code quality.
No credentials, production code, scheduling, installs or deployment are changed.
"""
def launcher(live):
    flag=" --run-local-trial" if live else ""
    return ("@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\n"
            "where py >nul 2>nul\r\nif errorlevel 1 goto use_python\r\n"
            f"py -3 -B tools\\wmm_local_diagnostic.py --save-report{flag}\r\n"
            "set \"rc=%errorlevel%\"\r\ngoto finish\r\n:use_python\r\n"
            f"python -B tools\\wmm_local_diagnostic.py --save-report{flag}\r\n"
            "set \"rc=%errorlevel%\"\r\n:finish\r\n"
            "echo Exit code: %rc%\r\nexit /b %rc%\r\n")

def build(root, destination, commit):
    if not isinstance(commit,str) or not re.fullmatch(r"[0-9a-f]{40}",commit):
        raise ValueError("invalid revision")
    root=Path(root)
    actual=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    if actual!=commit:
        raise ValueError("revision mismatch")
    entries={}
    for name in MODULES:
        rel="tools/"+name
        # Read committed bytes, not potentially modified worktree files.
        data=subprocess.check_output(["git","show",commit+":"+rel],cwd=root)
        if not data or len(data)>256000:
            raise ValueError("invalid module size")
        compile(data,rel,"exec")
        entries[rel]=data
    entries.update({"README.txt":README.encode(),"CHECK_WMM_AI.cmd":launcher(False).encode(),
                    "TEST_WMM_AI.cmd":launcher(True).encode()})
    manifest={"schema":"WMM_DIAGNOSTIC_PACKAGE_V1","source_commit":commit,
              "native_queue_attached":False,"installer":False,"production_deployed":False,
              "files":{name:hashlib.sha256(data).hexdigest() for name,data in sorted(entries.items())}}
    entries["manifest.json"]=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
    destination=Path(destination)
    with zipfile.ZipFile(destination,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(entries.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
    with zipfile.ZipFile(destination) as z:
        if z.testzip() is not None or set(z.namelist())!=set(entries):
            raise ValueError("ZIP verification failed")
        for name,data in entries.items():
            if z.read(name)!=data:
                raise ValueError("ZIP contents mismatch")
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.cwd())
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--commit",required=True)
    a=p.parse_args()
    print(json.dumps(build(a.root,a.output,a.commit),indent=2))
