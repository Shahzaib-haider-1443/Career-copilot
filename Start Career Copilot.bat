@echo off
rem Windows: double-click this file. It installs what is missing and starts the website. The Control Center opens by itself only the first time.
cd /d "%~dp0"
set PYTHONUTF8=1
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python 3 is not installed. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this file again.
  pause
  exit /b 1
)
%PY% -c "import fastapi, uvicorn" >nul 2>nul || (
  echo Installing the requirements ^(first run only^)...
  %PY% -m pip install -r requirements.txt
)
%PY% control.py --start
pause
