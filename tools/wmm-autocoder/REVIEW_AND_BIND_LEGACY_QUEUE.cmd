@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "ROOT=%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
) else (
  where python >nul 2>&1
  if errorlevel 1 exit /b 2
  python "%ROOT%tools\verify_package_integrity.py"
)
if errorlevel 1 (
  echo PACKAGE_INTEGRITY_HOLD: refusing queue migration.
  pause
  exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\REVIEW_AND_BIND_LEGACY_QUEUE.ps1"
if errorlevel 1 (
  echo LEGACY_BIND_HOLD: never auto-run historical work.
  pause
  exit /b 2
)
echo LEGACY_QUEUE_BOUND: old unfinished work quarantined for review.
pause
exit /b 0
