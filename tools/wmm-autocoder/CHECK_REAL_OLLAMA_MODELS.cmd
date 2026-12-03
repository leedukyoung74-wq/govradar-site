@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
echo WMM Local Ollama two-model LIVE inference check. No files edited; no cloud billing.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\VERIFY_WMM_AUTOCODER.ps1" -Mode probe
if errorlevel 1 (
  echo LIVE MODEL PROBE FAILED OR NOT CONFIGURED. No AI coding success is proven.
) else (
  echo LIVE MODEL PROBE PASSED. This does NOT mean a coding task ran.
)
pause
