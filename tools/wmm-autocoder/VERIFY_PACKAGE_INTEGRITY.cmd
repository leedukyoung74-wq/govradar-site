@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "tools\verify_package_integrity.py"
) else (
  python "tools\verify_package_integrity.py"
)
if errorlevel 1 (
  echo WMM PACKAGE INTEGRITY FAILED. Do not run installer.
  pause
  exit /b 2
)
echo Integrity manifest matches. This does NOT authenticate the publisher.
pause
