@echo off
chcp 65001 >nul
where ollama >nul 2>&1
if errorlevel 1 (
 echo Ollama installation not found. Install Ollama first.
 pause
 exit /b 2
)
ollama pull qwen2.5-coder:1.5b
if errorlevel 1 exit /b 2
ollama pull granite3.3:2b
if errorlevel 1 exit /b 2
ollama list
pause
