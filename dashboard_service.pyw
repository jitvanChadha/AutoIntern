"""Keeps the AutoIntern dashboard running in the background (started at login by Task Scheduler, or by
"Open AutoIntern.bat"). With pythonw.exe there is no window. If the dashboard stops, it is started again.
If one is already running, this exits. Output goes to logs/dashboard.log.

  pythonw dashboard_service.pyw [--port N]   run (does nothing if the dashboard is already up)
"""
import datetime
import os
import subprocess
import sys
import time
import urllib.request

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765
here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)
os.makedirs("logs", exist_ok=True)


def up():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    if up():
        return
    py = sys.executable.replace("pythonw.exe", "python.exe")
    log = open(os.path.join("logs", "dashboard.log"), "a", encoding="utf-8", buffering=1)
    quick_fails = 0
    while True:
        started = time.time()
        log.write(f"==== {datetime.datetime.now():%d %b %Y %H:%M} starting the dashboard ====\n")
        subprocess.run([py, "server.py", "--no-browser", "--port", str(PORT)], stdout=log, stderr=log,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        quick_fails = quick_fails + 1 if time.time() - started < 60 else 0
        if up():                      # someone else started one meanwhile: let it be
            return
        if quick_fails >= 5:          # failing at start-up: stop instead of looping; logs/dashboard.log says why
            log.write("dashboard failed 5 times in a row at start-up; giving up until next login\n")
            return
        time.sleep(10 * quick_fails or 5)


if __name__ == "__main__":
    main()
