@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
where python >nul 2>&1
if errorlevel 1 (
  echo Python is not installed or not in PATH.
  pause
  exit /b 2
)
python "%ROOT%tools\verify_package_integrity.py"
if errorlevel 1 (
  echo PACKAGE HASH CHECK FAILED.
  pause
  exit /b 2
)
python -m unittest discover -s "%ROOT%tests" -p "test_*.py" -v
if errorlevel 1 (
  echo OFFLINE SELF-TEST FAILED.
) else (
  echo OFFLINE SELF-TEST PASSED. Ollama live model is NOT tested by this command.
)
pause
