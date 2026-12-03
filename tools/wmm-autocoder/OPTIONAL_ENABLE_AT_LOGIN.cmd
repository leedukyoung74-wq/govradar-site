@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
echo WARNING: Optional logon autostart. This does not create a Scheduled Task.
echo Only use if no native TURNKEY or legacy automatic coder is active.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\REGISTER_WMM_AUTOSTART.ps1" -Enable
if errorlevel 1 echo Enable failed. Existing settings preserved.
pause
