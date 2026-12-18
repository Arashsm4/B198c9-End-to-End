@echo off
REM Start one local server from this folder. Close it with Ctrl+C, not with a second launcher.
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONPATH=%CD%"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto setup
if not exist "condition+monitoring+of+hydraulic+systems.zip" goto setup
echo Open http://127.0.0.1:8000/ in your browser. Press Ctrl+C to stop.
"%PY%" -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 pause
exit /b
:setup
echo Follow the dataset and Python setup in README.md first.
pause
