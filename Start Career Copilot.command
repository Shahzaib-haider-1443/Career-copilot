#!/bin/bash
# Mac: double-click this file. It installs what is missing and starts the website. The Control Center opens by itself only the first time.
cd "$(dirname "$0")"
export PYTHONUTF8=1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Install it from https://www.python.org/downloads/ and run this file again."; read -n 1 -s -r -p "Press any key to close"; exit 1
fi
python3 -c "import fastapi, uvicorn" >/dev/null 2>&1 || { echo "Installing the requirements (first run only)..."; python3 -m pip install -r requirements.txt; }
python3 control.py --start
