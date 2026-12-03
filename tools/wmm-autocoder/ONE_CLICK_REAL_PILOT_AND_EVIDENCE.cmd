@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "ROOT=%~dp0"
echo ================================================================
echo WMM FIRST REAL PC AUTOCODE PILOT - OPTIONAL ONE CLICK
echo Installs two FREE local Ollama models if missing; downloads use internet.
echo Does NOT enable login startup, push, merge, publish or add Windows Tasks.
echo NEVER run beside native TURNKEY or an older AutoCoder worker.
echo ================================================================
if not defined LOCALAPPDATA (
  echo LOCALAPPDATA_MISSING: unable to locate safe local evidence path.
  pause
  exit /b 2
)
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
) else (
  where python >nul 2>&1
  if errorlevel 1 (
    echo PYTHON_MISSING: install Python 3.10+ first.
    pause
    exit /b 2
  )
  python "%ROOT%tools\verify_package_integrity.py"
)
if errorlevel 1 (
  echo INTEGRITY_HOLD: package files changed; no models or coding launched.
  pause
  exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\START_WMM_AUTOCODER.ps1" -InstallFreeModels -PilotOnce
if errorlevel 1 (
  echo LIVE_PILOT_HOLD: review previous errors. Do not start background automation.
  pause
  exit /b 2
)
call "%ROOT%EXPORT_FIRST_PILOT_EVIDENCE.cmd"
if errorlevel 1 (
  echo RECEIPT_HOLD: pilot output not independently cross-checked.
  pause
  exit /b 2
)
echo VERIFIED_LOCAL_RECEIPT_READY_UNATTESTED:
echo %LOCALAPPDATA%\WMM\LocalAutoCoder\exports\WMM_FIRST_PILOT_RECEIPT.json
echo Upload ONLY this privacy-minimized receipt to ChatGPT for review.
pause
exit /b 0
