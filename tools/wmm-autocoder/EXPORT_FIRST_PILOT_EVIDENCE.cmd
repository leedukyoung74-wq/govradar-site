@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
set "STATE=%LOCALAPPDATA%\WMM\LocalAutoCoder"
echo WMM first pilot privacy-minimized evidence (NO NETWORK, NO DEPLOY)
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
  if errorlevel 1 exit /b 2
  py -3 "%ROOT%tools\export_first_pilot_receipt.py" --state "%STATE%" --engine "%ROOT%tools\wmm_local_autocoder.py"
) else (
  python "%ROOT%tools\verify_package_integrity.py"
  if errorlevel 1 exit /b 2
  python "%ROOT%tools\export_first_pilot_receipt.py" --state "%STATE%" --engine "%ROOT%tools\wmm_local_autocoder.py"
)
if errorlevel 1 (
  echo PILOT_EVIDENCE_HOLD. Check the report, model probe and commit audit.
  exit /b 2
)
echo Evidence ready: "%STATE%\exports\WMM_FIRST_PILOT_RECEIPT.json"
echo Attach the receipt to the WMM conversation for verification; never attach keys.
