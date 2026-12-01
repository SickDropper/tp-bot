@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
taskkill /FI "WINDOWTITLE eq tp-flusher" /F >nul 2>&1
start "tp-flusher" ".venv\Scripts\python.exe" outbox.py
".venv\Scripts\python.exe" scheduler.py
pause