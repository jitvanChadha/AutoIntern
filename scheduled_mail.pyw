"""The daily 9:00 IST mail run (Task Scheduler, pythonw, no window): sends every recruiter email Jitvan approved.
Output goes to logs/mail.log."""
import datetime
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)
sys.path.insert(0, here)
os.makedirs("logs", exist_ok=True)
log = open(os.path.join("logs", "mail.log"), "a", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = log
print(f"==== {datetime.datetime.now():%d %b %Y %H:%M} ====")
try:
    import recruiter
    done = recruiter.send_approved()
    for r in done:
        print(f"{r['id']} {r['company']} -> {r['to']}: " + ("sent" if r["ok"] else f"NOT sent ({r['why']})"))
    if not done:
        print("nothing approved")
except Exception as e:
    print("failed:", type(e).__name__, e)
