@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
if not defined LOCALAPPDATA (
 echo HOLD: LOCALAPPDATA_MISSING
 exit /b 2
)
where py >nul 2>&1
if not errorlevel 1 (
 py -3 "%ROOT%tools\verify_package_integrity.py"
 if errorlevel 1 exit /b 2
 py -3 "%ROOT%tools\wmm_supervisor.py"
) else (
 where python >nul 2>&1
 if errorlevel 1 exit /b 2
 python "%ROOT%tools\verify_package_integrity.py"
 if errorlevel 1 exit /b 2
 python "%ROOT%tools\wmm_supervisor.py"
)
if errorlevel 1 (
 echo SUPERVISOR_HOLD - Inspect supervisor_status.json in the local state folder.
 exit /b 2
)
