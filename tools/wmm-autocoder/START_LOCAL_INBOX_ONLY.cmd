@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\START_WMM_AUTOCODER.ps1" -LocalInboxOnly
echo.
echo WMM AutoCoder has stopped. See messages above.
pause
