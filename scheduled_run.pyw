"""What the daily scheduled task runs (with pythonw.exe: no console window, so nothing can Ctrl+C it).
Output goes to logs/refresh.log."""
import datetime
import os
import runpy
import sys
import traceback

here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)
sys.path.insert(0, here)
os.makedirs("logs", exist_ok=True)
log = open(os.path.join("logs", "refresh.log"), "a", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = log
print(f"==== {datetime.datetime.now():%d %b %Y %H:%M} ====")
# re-checking every old listing is the heavy part, so do it once a day; later runs only look for new ones
state = os.path.join("logs", "last_recheck.txt")
today = datetime.date.today().isoformat()
first_today = not os.path.exists(state) or open(state).read().strip() != today
sys.argv = ["refresh.py"] + ([] if first_today else ["--no-recheck"])
print("re-checking old listings" if first_today else "new listings only (old ones were re-checked earlier today)")
try:
    runpy.run_path("refresh.py", run_name="__main__")
    if first_today:
        open(state, "w").write(today)
except SystemExit:
    pass
except Exception:
    traceback.print_exc()
print("==== finished", f"{datetime.datetime.now():%H:%M}", "====\n")
