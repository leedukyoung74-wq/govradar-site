@echo off
chcp 65001 >nul
where ollama >nul 2>&1
if errorlevel 1 (
 echo Ollama installation not found. Install Ollama first.
 pause
 exit /b 2
)
ollama pull qwen2.5-coder:3b
if errorlevel 1 exit /b 2
ollama pull qwen2.5:3b
if errorlevel 1 exit /b 2
ollama list
pause
