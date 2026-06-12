@echo off
cd /d "%~dp0"
python pomodoro.py
if not errorlevel 1 goto end
py pomodoro.py
if not errorlevel 1 goto end
echo.
echo Python not found. Please install from https://www.python.org/downloads/
pause
:end
