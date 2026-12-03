@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
) else (
  python "%ROOT%tools\verify_package_integrity.py"
)
if errorlevel 1 (
  echo Package integrity failed or Python unavailable. No worker started.
  pause
  exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\START_WMM_AUTOCODER.ps1"
echo.
echo WMM AutoCoder has stopped. See messages above.
pause
