@echo off
REM Build the local Python environment once. The wheels are already here; no internet pilgrimage required.
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONPATH="
if exist ".venv" goto existing
set "BASE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if exist "%BASE%" goto local
py -3.14 -m venv .venv
goto check
:local
"%BASE%" -m venv .venv
:check
if errorlevel 1 goto failed
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --no-index --find-links "offline\win64-py314" -r requirements-runtime.txt
if errorlevel 1 goto failed
"%PY%" -m pip check
if errorlevel 1 goto failed
"%PY%" -m scripts.verify_evidence
if errorlevel 1 goto failed
echo Setup complete. Start the dashboard with Start-B198.cmd.
pause
exit /b 0
:existing
echo Found an existing .venv. Use Start-B198.cmd or extract a fresh copy for a clean installation.
pause
exit /b 2
:failed
echo Setup failed. Check 64-bit CPython 3.14 and the instructions in START-HERE.html.
pause
exit /b 1
