"""Windows CI-only: a startup safety fault must return HOLD code 2.

It uses an intentionally nonexistent repo path; no models are downloaded.
"""
import os
from pathlib import Path
import subprocess
import sys

if os.name != 'nt':
    raise SystemExit('Windows-only; use windows-latest')
root=Path(__file__).resolve().parents[1]
script=root/'scripts'/'START_WMM_AUTOCODER.ps1'
missing=root/'__WMM_TEST_NONEXISTENT_REPO_DO_NOT_CREATE__'
assert not missing.exists()
proc=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass',
                     '-File',str(script),'-RepoPath',str(missing)],
                    capture_output=True,text=True,timeout=40)
assert proc.returncode == 2, (proc.returncode, proc.stdout[-600:], proc.stderr[-600:])
print('STARTUP_SAFETY_FAULT_EXIT_2_PASS: no real Ollama or work order')
