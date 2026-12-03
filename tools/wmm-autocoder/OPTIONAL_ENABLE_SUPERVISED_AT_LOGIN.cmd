@echo off
setlocal
set "ROOT=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\REGISTER_WMM_AUTOSTART.ps1" -Enable -Supervised
if errorlevel 1 exit /b 2
echo Opt-in startup configured. No task created; login required.
