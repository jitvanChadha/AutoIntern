"""Old name, kept so earlier notes still work. Use desk.py instead:

  python mark.py applied  "<id or url piece>" "note"   ->  python desk.py mark <id> applied "note"
  python mark.py status   "<id or url piece>" Skipped  ->  python desk.py mark <id> skipped
  python mark.py list     [sheet]                      ->  python desk.py next -s <sheet>
"""
import subprocess
import sys
from pathlib import Path

desk = [sys.executable, str(Path(__file__).with_name("desk.py"))]
a = sys.argv[1:] or ["list"]
if a[0] == "list":
    cmd = desk + ["next", "-n", "100", "--flagged"] + (["-s", a[1]] if len(a) > 1 else [])
elif a[0] == "applied" and len(a) >= 2:
    cmd = desk + ["mark", a[1], "applied"] + a[2:3]
elif a[0] == "status" and len(a) >= 3:
    cmd = desk + ["mark", a[1], a[2].lower()] + a[3:4]
else:
    sys.exit(__doc__)
sys.exit(subprocess.call(cmd))
