@echo off
cd /d "%~dp0"
set "PY="
if exist "..\backend\.venv\Scripts\python.exe" set "PY=..\backend\.venv\Scripts\python.exe"
if not defined PY if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY (
  py -3.13 -m venv .venv
  if errorlevel 1 goto fail
  set "PY=.venv\Scripts\python.exe"
)
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8000 in your browser after the server starts.
"%PY%" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup failed. Check Python 3.13, internet access and README.md.
pause
exit /b 1
