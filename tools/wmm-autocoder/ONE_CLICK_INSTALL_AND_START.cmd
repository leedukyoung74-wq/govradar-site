@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
echo ===============================================================
echo WMM LOCAL AI AUTOCODER v0.9 - ONE CLICK FREE MODEL SETUP
 echo No cloud AI API, no billing, no remote push or deployment.
echo ===============================================================
echo This opt-in installs the two FREE local Ollama models if needed.
echo Model downloads can consume several GB and require internet access.
echo Existing TURNKEY/native scheduler conflicts are checked first.
echo Verifying packaged file hashes before model installation...
where py >nul 2>&1
if not errorlevel 1 (
  py -3 "%ROOT%tools\verify_package_integrity.py"
) else (
  python "%ROOT%tools\verify_package_integrity.py"
)
if errorlevel 1 (
  echo WMM INTEGRITY FAILED. Do not run the installer.
  pause
  exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\START_WMM_AUTOCODER.ps1" -InstallFreeModels
if errorlevel 1 (
  echo.
  echo AUTOCODER START FAILED. See error above; no deployment was attempted.
) else (
  echo.
  echo Local worker stopped normally.
)
pause
