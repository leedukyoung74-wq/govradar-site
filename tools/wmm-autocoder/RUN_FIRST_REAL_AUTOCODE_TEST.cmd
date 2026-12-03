@echo off
setlocal
chcp 65001 >nul
set "ROOT=%~dp0"
echo WMM v0.10 REAL PC MODEL + GITHUB #487 ONE-TIME PILOT
 echo No scheduler, no remote push or production deploy.
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
) else (
  python "%ROOT%tools\verify_package_integrity.py"
)
if errorlevel 1 (
  echo INTEGRITY FAILED. Refusing pilot.
  pause
  exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\START_WMM_AUTOCODER.ps1" -PilotOnce
if errorlevel 1 (
  echo PILOT DID NOT PASS. Read the failure text and local reports.
  pause
  exit /b 2
)
echo PILOT COMPLETE. Check the audit report before enabling background startup.
pause
