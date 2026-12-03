@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\REGISTER_WMM_AUTOSTART.ps1" -Disable
pause
