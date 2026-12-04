@echo off
cd /d C:\Users\vboxuser\Desktop\tp-bot
set PYTHONIOENCODING=utf-8
set MAX_PER_DAY=80
set SPACING_MIN=40
set SPACING_MAX=110
set DRYRUN=0

taskkill /FI "WINDOWTITLE eq tp-outbox*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq tp-watch*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq tp-check*" /F >nul 2>&1

if /i "%~1"=="reset" (
    .venv\Scripts\python.exe -m tools.resetweek
    timeout /t 3 /nobreak >nul
)

start "tp-outbox" cmd /c ".venv\Scripts\python.exe -m outbox"
start "tp-watch" cmd /c ".venv\Scripts\python.exe -m tools.watch"
start "tp-check" cmd /c ".venv\Scripts\python.exe -m tools.check"

.venv\Scripts\python.exe -m scheduler

timeout /t 15 /nobreak >nul
taskkill /FI "WINDOWTITLE eq tp-outbox*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq tp-watch*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq tp-check*" /F >nul 2>&1
echo.
echo Gotowe.
pause