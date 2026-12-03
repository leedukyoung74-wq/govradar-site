@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
echo WMM SUPERVISOR RECOVERY ACKNOWLEDGEMENT - NO AUTOSTART, NO DEPLOY

echo First confirm the previous worker has stopped and review held tasks.
echo This quarantines RUNNING tasks; it NEVER replays an interrupted patch.
set "WMM_ACK="
set /p "WMM_ACK=Type REVIEWED only if you have inspected the previous failure: "
if not "%WMM_ACK%"=="REVIEWED" (
  echo SAFETY_HOLD: explicit review required.
  exit /b 2
)
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
  if errorlevel 1 exit /b 2
  py -3 "%ROOT%tools\wmm_supervisor.py" --acknowledge-prior-session --confirm REVIEWED
) else (
  where python >nul 2>&1
  if errorlevel 1 exit /b 2
  python "%ROOT%tools\verify_package_integrity.py"
  if errorlevel 1 exit /b 2
  python "%ROOT%tools\wmm_supervisor.py" --acknowledge-prior-session --confirm REVIEWED
)
if errorlevel 1 (
  echo ACKNOWLEDGEMENT_HOLD: check the status and do not enable automatic startup.
  exit /b 2
)
echo Previous unsafe session acknowledged. Tasks that were RUNNING are HELD.
echo The worker was NOT started; inspect the queue before any new run.
exit /b 0
