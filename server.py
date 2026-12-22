"""Local dashboard for the internship automation.

  python server.py          -> opens http://127.0.0.1:8765 in your browser

Only listens on this computer (127.0.0.1). Uses the same code as refresh.py / mark.py / ats.py,
so the sheet, reports and config stay the single source of truth.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from openpyxl import load_workbook

import ats
import linkedin_mail
import recruiter
import sheet_ops
from brief import brief
import setup_cfg
from common import CFG, HERE, classify, resolve_paths, tab

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765
UI = HERE / "ui"
REPORTS = HERE / CFG.get("reports_dir", "reports")
LOG = HERE / "logs" / "refresh.log"
TASK = "Internship Refresh"
SHEET_LOCK = threading.Lock()
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# ------------------------------------------------------------------ refresh runs started from the dashboard
RUN = {"proc": None, "log": [], "args": [], "started": None, "ended": None, "code": None}
REACHING, REACH_LOCK = set(), threading.Lock()   # listing ids with a recruiter search running


def start_reach(row):
    """Look for a recruiter email in the background. False when one is already running for this listing."""
    with REACH_LOCK:
        if row["id"] in REACHING:
            return False
        REACHING.add(row["id"])

    def work():
        try:
            recruiter.reach(row)
        except Exception as e:  # record it so the dashboard can say what happened
            store = recruiter.load_store()
            store[row["id"]] = {"company": row.get("company"), "role": row.get("role"), "email": None,
                                "status": "none", "why": f"error ({type(e).__name__})",
                                "at": dt.datetime.now().isoformat(timespec="seconds")}
            recruiter.save_store(store)
        finally:
            with REACH_LOCK:
                REACHING.discard(row["id"])

    threading.Thread(target=work, daemon=True).start()
    return True


def reach_on_apply(row):
    rs = setup_cfg.recruiter_settings(load_cfg())
    return bool(row.get("applied")) and rs["enabled"] and rs["auto_on_apply"] and start_reach(row)


def start_refresh(role=None, dry_run=False, no_recheck=False):
    if RUN["proc"] and RUN["proc"].poll() is None:
        raise RuntimeError("A refresh is already running.")
    if role and role not in CFG["roles"]:
        raise ValueError("Unknown sheet.")
    args = [sys.executable, "-u", str(HERE / "refresh.py")]
    if role:
        args += ["--role", role]
    if dry_run:
        args.append("--dry-run")
    if no_recheck:
        args.append("--no-recheck")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.Popen(args, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", env=env, creationflags=NO_WINDOW)
    RUN.update(proc=p, log=[], args=args[3:], started=dt.datetime.now(), ended=None, code=None)

    def pump():
        for line in p.stdout:
            RUN["log"].append(line.rstrip("\n"))
        RUN["code"], RUN["ended"] = p.wait(), dt.datetime.now()

    threading.Thread(target=pump, daemon=True).start()


def refresh_state():
    running = bool(RUN["proc"] and RUN["proc"].poll() is None)
    return {"running": running, "args": RUN["args"], "log": RUN["log"][-400:], "code": RUN["code"],
            "started": RUN["started"].isoformat(timespec="seconds") if RUN["started"] else None,
            "ended": RUN["ended"].isoformat(timespec="seconds") if RUN["ended"] else None}


def refresh_busy():
    return bool(RUN["proc"] and RUN["proc"].poll() is None and "--dry-run" not in RUN["args"])


# ------------------------------------------------------------------ sheet (all edits go through sheet_ops)
def _guard_refresh():
    if refresh_busy():
        raise RuntimeError("A refresh started here is still running. It keeps your changes, but try again in a minute.")


# ------------------------------------------------------------------ config, reports, schedule
def answers():
    return json.loads((HERE / "answers.json").read_text(encoding="utf-8"))


def load_cfg():
    return json.loads((HERE / "config.json").read_text(encoding="utf-8"))


def first_run():
    """True until the person saves their own setup (config.json is still the example's copy)."""
    ex = HERE / "config.example.json"
    return ex.exists() and load_cfg() == json.loads(ex.read_text(encoding="utf-8"))


def save_setup(body):
    new = setup_cfg.apply_setup(load_cfg(), body)
    save_cfg(new)
    out = setup_cfg.setup_view(new, False)
    try:  # add tabs for new roles now; if the sheet is busy, the next write adds them
        with sheet_ops.sheet_lock(wait=10):
            wb = load_workbook(CFG["sheet"])
            n = len(wb.sheetnames)
            for role in new["roles"]:
                tab(wb, role)
            if len(wb.sheetnames) != n:
                wb.save(CFG["sheet"])
    except (PermissionError, sheet_ops.SheetBusy):
        out["warning"] = "Setup saved. The sheet is open or busy, so the new tabs will be added the next time it's written to."
    return out


def save_resume(role, data):
    role = (role or "").strip()
    if not role or len(role) > 31 or setup_cfg.BAD_NAME.search(role):
        raise ValueError("Pick a role for this resume.")
    if not data.startswith(b"%PDF"):
        raise ValueError("That file isn't a PDF. Export your resume as a PDF and try again.")
    rel = setup_cfg.resume_path(role)
    dest = HERE / rel
    dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(data)
    c = load_cfg()
    if role in c["roles"]:
        c.setdefault("resumes", {})[role] = rel
        save_cfg(c)
    return {"role": role, "resume": dest.name, "has_resume": True}


def save_cfg(c):
    (HERE / "config.json").write_text(json.dumps(c, indent=2, ensure_ascii=False), encoding="utf-8")
    CFG.clear()
    CFG.update(c)  # keep this process in step; refresh runs read the file fresh
    resolve_paths(CFG)
    if os.environ.get("DESK_SHEET"):  # testing on a copy of the sheet: keep pointing at the copy
        CFG["sheet"] = os.environ["DESK_SHEET"]


BOARD_RX = {"greenhouse": r"[A-Za-z0-9_.-]{1,80}", "lever": r"[A-Za-z0-9_.-]{1,80}", "ashby": r"[A-Za-z0-9_.%-]{1,80}",
            "workday": r"[A-Za-z0-9-]+\.wd\d+\.myworkdayjobs\.com\|[A-Za-z0-9_-]+\|[A-Za-z0-9_-]+"}


def check_board(kind, board):
    """Board ids end up inside request URLs, so only allow the shapes each hiring system really uses."""
    if kind not in ats.ADAPTERS:
        raise ValueError("Unknown hiring system.")
    if not isinstance(board, str) or not re.fullmatch(BOARD_RX[kind], board.strip()):
        raise ValueError("That board id doesn't look right. Use Detect on a careers page link to fill it in.")
    return board.strip()


def text(body, key, limit=200):
    v = body.get(key)
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"Missing {key}.")
    return v.strip()[:limit]


def reports():
    return sorted((p.stem for p in REPORTS.glob("*.md")), reverse=True) if REPORTS.exists() else []


def ps(cmd):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60,
                       creationflags=NO_WINDOW)
    return r.stdout.strip(), r.returncode


def schedule():
    out, code = ps(f"$t=Get-ScheduledTask -TaskName '{TASK}' -ErrorAction SilentlyContinue; if ($t) {{ $i=$t|Get-ScheduledTaskInfo; "
                   "[pscustomobject]@{state=\"$($t.State)\"; next=$i.NextRunTime.ToString('s'); last=$i.LastRunTime.ToString('s'); "
                   "result=$i.LastTaskResult; at=$t.Triggers[0].StartBoundary; every=\"$($t.Triggers[0].Repetition.Interval)\"} | ConvertTo-Json }")
    if not out:
        return {"installed": False}
    d = json.loads(out)
    d["installed"] = True
    d["time"] = (d.get("at") or "")[11:16]
    m = re.fullmatch(r"PT(\d+)H", d.get("every") or "")
    d["every_hours"] = int(m.group(1)) if m else 24
    d["ok"] = d.get("result") in (0, 267011)  # 267011 = never run yet
    tail = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-30:] if LOG.exists() else []
    d["log"] = tail
    return d


def open_path(what, role=None, name=None):
    if what == "sheet":
        p = Path(CFG["sheet"])
    elif what == "resume":
        p = Path(CFG["resumes"][role])
    elif what == "report":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[a-z-]*", name or ""):
            raise ValueError("bad report name")
        p = REPORTS / f"{name}.md"
    elif what == "folder":
        p = HERE
    elif what == "draft":
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name or ""):
            raise ValueError("bad draft name")
        p = recruiter.OUTBOX / f"{name}.eml"
    else:
        raise ValueError("unknown item")
    if not p.exists():
        raise FileNotFoundError(f"{p.name} was not found.")
    os.startfile(p)
    return {"opened": p.name}


# ------------------------------------------------------------------ HTTP
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")                          # no other site can frame the dashboard
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _guard(self, post=False, ctype="application/json"):
        # Only this machine's browser, on this exact address (blocks other websites and DNS rebinding)
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return False
        if post:
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc not in ALLOWED_HOSTS:
                return False
            if ctype not in (self.headers.get("Content-Type") or ""):
                return False
        return True

    def _resume_upload(self):
        if not self._guard(post=True, ctype="application/pdf"):
            return self._send(403, {"error": "forbidden"})
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 < size <= 5_000_000:
            return self._send(413, {"error": "Resumes should be a PDF under 5 MB."})
        data = self.rfile.read(size)
        role = parse_qs(urlparse(self.path).query).get("role", [""])[0]
        try:
            return self._send(200, save_resume(role, data))
        except (ValueError, OSError) as e:
            return self._send(400, {"error": str(e)})

    def do_GET(self):
        if not self._guard():
            return self._send(403, {"error": "forbidden"})
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self._send(200, (UI / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/ui/"):
                f = (UI / u.path[4:]).resolve()
                if UI.resolve() not in f.parents or not f.is_file():
                    return self._send(404, {"error": "not found"})
                if f.suffix in (".png", ".webp"):
                    return self._send(200, f.read_bytes(), "image/" + f.suffix[1:])
                ctype = {".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}.get(f.suffix, "text/plain")
                return self._send(200, f.read_bytes(), ctype + "; charset=utf-8")
            if u.path == "/api/listings":
                return self._send(200, {"roles": list(CFG["roles"]), "listings": sheet_ops.listings(),
                                        "statuses": sheet_ops.STATUSES})
            if u.path == "/api/answers":
                return self._send(200, answers())
            if u.path == "/api/brief":
                return self._send(200, brief(sheet_ops.find(q.get("id", ""))))
            if u.path == "/api/refresh":
                return self._send(200, refresh_state())
            if u.path == "/api/reports":
                return self._send(200, {"reports": reports()})
            if u.path == "/api/report":
                name = q.get("name", "")
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[a-z-]*", name) or not (REPORTS / f"{name}.md").exists():
                    return self._send(404, {"error": "No report for that day."})
                return self._send(200, {"name": name, "text": (REPORTS / f"{name}.md").read_text(encoding="utf-8")})
            if u.path == "/api/config":
                return self._send(200, load_cfg())
            if u.path == "/api/setup":
                return self._send(200, setup_cfg.setup_view(load_cfg(), first_run()))
            if u.path == "/api/schedule":
                return self._send(200, schedule())
            if u.path == "/api/reach":
                store = recruiter.load_store()
                if q.get("check") == "1" and recruiter.check_sent(store, recruiter._settings()):
                    recruiter.save_store(store)
                with REACH_LOCK:
                    running = sorted(REACHING)
                return self._send(200, {"store": store, "running": running})
            if u.path == "/api/reach/preview":
                return self._send(200, recruiter.preview(q.get("id", "")[:400]))
            if u.path == "/api/linkedin":
                return self._send(200, {"configured": linkedin_mail.alerts_configured(),
                                        "example": (HERE / "secrets.example.env").exists()})
            return self._send(404, {"error": "not found"})
        except LookupError as e:
            return self._send(404, {"error": str(e).strip("'")})
        except Exception as e:
            return self._send(500, {"error": str(e)})

    def do_POST(self):
        if urlparse(self.path).path == "/api/setup/resume":
            return self._resume_upload()
        if not self._guard(post=True):
            return self._send(403, {"error": "forbidden"})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if size > 200_000:
                return self._send(413, {"error": "That request is too large."})
            body = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self._send(400, {"error": "bad JSON"})
        p = urlparse(self.path).path
        try:
            if p == "/api/setup":
                return self._send(200, save_setup(body))
            if p == "/api/mark":
                note = body.get("note")
                if note is not None and not isinstance(note, str):
                    raise ValueError("Notes must be text.")
                r = sheet_ops.update_row(text(body, "id", 400), text(body, "action", 20),
                                         body.get("status"), note[:2000] if note else note)
                was_todo = body.get("action") == "applied" or body.get("status") == "Applied"
                return self._send(200, {**r, "reaching": bool(was_todo and reach_on_apply(r))})
            if p == "/api/reach":
                row = sheet_ops.find(text(body, "id", 400))
                if not row.get("applied"):
                    raise ValueError("Mark it applied first.")
                return self._send(200, {"started": start_reach(row)})
            if p == "/api/reach/approve":
                if body.get("confirm") is not True:
                    raise ValueError("Confirm before approving.")
                return self._send(200, recruiter.approve(text(body, "id", 400)))
            if p == "/api/reach/send":
                if body.get("confirm") is not True:      # the dashboard's confirm dialog sets this
                    raise ValueError("Confirm before sending.")
                return self._send(200, recruiter.send(text(body, "id", 400)))
            if p == "/api/reach/sent":
                return self._send(200, recruiter.mark_sent(text(body, "id", 400)))
            if p == "/api/add":
                return self._send(200, sheet_ops.add_listing(body))
            if p == "/api/classify":
                role = body.get("role")
                return self._send(200, {"sheet": classify(role[:300] if isinstance(role, str) else "", "")})
            if p == "/api/refresh":
                start_refresh(body.get("role") or None, bool(body.get("dry_run")), bool(body.get("no_recheck")))
                return self._send(200, refresh_state())
            if p == "/api/refresh/stop":
                if RUN["proc"] and RUN["proc"].poll() is None:
                    RUN["proc"].terminate()
                return self._send(200, refresh_state())
            if p == "/api/open":
                return self._send(200, open_path(body.get("what"), body.get("role"), body.get("name")))
            if p == "/api/ats/detect":
                url = text(body, "url", 2000)
                if not re.match(r"https?://", url):
                    raise ValueError("Paste a full link starting with https://")
                kind, board = ats.detect(url)
                return self._send(200, {"ats": kind, "board": board})
            if p == "/api/ats/test":
                board = check_board(body.get("ats"), body.get("board"))
                jobs = ats.ADAPTERS[body["ats"]](board)
                ints = ats.internships(body["ats"], board, jobs)
                return self._send(200, {"total": len(jobs), "internships": ints})
            if p == "/api/config/settings":
                c = load_cfg()
                if "min_stipend_per_month" in body:
                    v = int(body["min_stipend_per_month"])
                    if not 0 <= v <= 500000:
                        raise ValueError("Minimum stipend should be between 0 and 5,00,000.")
                    c["min_stipend_per_month"] = v
                if "caution_companies" in body:
                    names = body["caution_companies"]
                    if not isinstance(names, list) or not all(isinstance(x, str) for x in names):
                        raise ValueError("Flagged companies should be a list of names.")
                    c["caution_companies"] = sorted({x.strip().lower()[:80] for x in names if x.strip()})
                if "remove_closed_unapplied" in body:
                    c["remove_closed_unapplied"] = bool(body["remove_closed_unapplied"])
                save_cfg(c)
                return self._send(200, c)
            if p == "/api/config/board":
                c = load_cfg()
                company = text(body, "company", 80)
                boards = [b for b in c.get("company_boards", []) if b["company"].lower() != company.lower()]
                if not body.get("remove"):
                    board = check_board(body.get("ats"), body.get("board"))
                    raw = body.get("roles") or {}
                    if not isinstance(raw, dict):
                        raise ValueError("Pick at least one sheet and a title pattern for it.")
                    roles = {k: v.strip()[:200] for k, v in raw.items() if isinstance(v, str) and v.strip() and k in c["roles"]}
                    for v in roles.values():
                        try:
                            re.compile(v)
                        except re.error:
                            raise ValueError(f"This title pattern isn't valid: {v}") from None
                    if not roles:
                        raise ValueError("Pick at least one sheet and a title pattern for it.")
                    boards.append({"company": company, "ats": body["ats"], "board": board, "roles": roles})
                c["company_boards"] = boards
                save_cfg(c)
                return self._send(200, c)
            if p == "/api/schedule":
                if body.get("action") not in ("run", "remove", "install"):
                    raise ValueError("Unknown schedule action.")
                if body.get("action") == "run":
                    ps(f"Start-ScheduledTask -TaskName '{TASK}'")
                elif body.get("action") == "remove":
                    ps(f"Unregister-ScheduledTask -TaskName '{TASK}' -Confirm:$false")
                elif body.get("action") == "install":
                    t = body.get("time", "09:00")
                    if not isinstance(t, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t):
                        raise ValueError("Use a 24-hour time like 09:00.")
                    hours = int(body.get("every_hours", 3))
                    if hours not in (1, 2, 3, 4, 6, 8, 12, 24):
                        raise ValueError("Pick how often from the list.")
                    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                    str(HERE / "install_task.ps1"), "-Time", t, "-EveryHours",
                                    str(hours)], capture_output=True, timeout=60,
                                   creationflags=NO_WINDOW)
                return self._send(200, schedule())
            return self._send(404, {"error": "not found"})
        except (KeyError, ValueError, LookupError, RuntimeError, FileNotFoundError, PermissionError) as e:
            return self._send(400, {"error": str(e).strip("'")})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    print("AutoIntern running at", url, "(close this window to stop)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
