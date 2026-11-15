"""Starts the Career Copilot server and opens it in your default web browser.

Works the same on Windows, macOS, and Linux:
    python3 start.py          (Mac/Linux)
    python start.py           (Windows)

Or just double-click start.command on Mac, or start.bat on Windows.
"""
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
HOST = "127.0.0.1"
PORT = 8000
URL = f"http://{HOST}:{PORT}"


def open_browser_when_ready():
    time.sleep(1.5)
    webbrowser.open(URL)


def main():
    print("Career Copilot")
    print("--------------")
    print(f"Starting the server... your browser will open automatically at {URL}")
    print("Keep this window open while you use the app. Press Ctrl+C here to stop it.\n")
    threading.Thread(target=open_browser_when_ready, daemon=True).start()
    try:
        subprocess.run(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", HOST, "--port", str(PORT)],
            cwd=str(BACKEND),
            check=True,
        )
    except KeyboardInterrupt:
        print("\nStopped.")
    except subprocess.CalledProcessError:
        print("\nThe server stopped unexpectedly. Make sure dependencies are installed:")
        print(f"    {sys.executable} -m pip install -r requirements.txt")


if __name__ == "__main__":
    main()
