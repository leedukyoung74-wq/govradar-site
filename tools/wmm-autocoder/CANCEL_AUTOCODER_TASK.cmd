@echo off
setlocal
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\CANCEL_WMM_TASK.ps1" %*
if errorlevel 1 (
  echo Local cancellation could not be confirmed. Inspect status before retrying.
  pause
  exit /b 2
)
echo Cancellation request recorded. A running Ollama call is NOT killed immediately.
pause
