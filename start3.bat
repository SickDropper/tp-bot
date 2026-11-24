@echo off
cd /d C:\Users\vboxuser\Desktop\tp-bot
set PYTHONIOENCODING=utf-8
set MAX_PER_DAY=14
set SPACING_MIN=600
set SPACING_MAX=18000

start "tp-outbox" cmd /c python -m outbox
python -m tools.run3

taskkill /FI "WINDOWTITLE eq tp-outbox*" /F >nul 2>&1
echo.
echo Gotowe.
pause