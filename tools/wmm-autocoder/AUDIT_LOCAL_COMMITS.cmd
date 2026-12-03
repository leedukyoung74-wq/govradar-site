@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
echo WMM Local reviewed Git commit readback. No network writes, no push/deploy.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\VERIFY_WMM_AUTOCODER.ps1" -Mode audit
if errorlevel 1 (
  echo AUDIT HOLD: at least one report was missing, blocked, or tampered with.
) else (
  echo AUDIT PASS: Git commit scope and digest confirmed locally; AI model provenance NOT independently attested.
)
pause
