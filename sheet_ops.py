"""Every change to Internships.xlsx goes through here: the dashboard, desk.py (Claude's tool) and refresh.py.

- sheet_lock(): one writer at a time, across processes.
- row ids: short and stable (from the posting link), so "mark a3f9c2 applied" needs no long URLs.
- merge_user_edits(): a refresh that ran for minutes keeps anything you marked meanwhile.
"""
import datetime as dt
import hashlib
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path

from openpyxl import load_workbook

from common import CFG, HERE, classify, fit_for, is_caution, read_sheet, tab, write_sheet

LOCK = HERE / "logs" / "sheet.lock"
USER_FIELDS = ("Applied", "Status", "Applied on", "Notes")
STATUSES = ["To apply", "Applied", "Interview", "Offer", "Rejected", "Skipped", "Closed"]


class SheetBusy(RuntimeError):
    pass


@contextmanager
def sheet_lock(wait=30):
    LOCK.parent.mkdir(exist_ok=True)
    end = time.time() + wait
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                stale = time.time() - LOCK.stat().st_mtime > 120  # left behind by a crash
            except FileNotFoundError:  # released between our two checks
                continue
            if stale:
                LOCK.unlink(missing_ok=True)
                continue
            if time.time() > end:
                raise SheetBusy("The sheet is being saved by another task. Try again in a minute.")
            time.sleep(0.3)
    try:
        yield
    finally:
        LOCK.unlink(missing_ok=True)


def save(wb):
    try:
        wb.save(CFG["sheet"])
    except PermissionError:
        raise RuntimeError("Internships.xlsx is open in Excel. Close it, then try again.") from None


def row_id(r):
    key = r.get("_link") or f"{r.get('Company')}|{r.get('Role')}"
    return hashlib.sha1(str(key).encode()).hexdigest()[:6]


def canonical_url(url):
    m = re.search(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?]*?-)?(\d+)", url or "")
    return f"https://www.linkedin.com/jobs/view/{m.group(1)}/" if m else (url or "").strip()


def _val(v):
    return v.strftime("%Y-%m-%d") if isinstance(v, (dt.datetime, dt.date)) else v


def _found(notes):
    m = re.search(r"Found (\d{1,2}) ([A-Z][a-z]{2})", str(notes or ""))
    return f"{m.group(1)} {m.group(2)}" if m else None


def is_todo(r):
    return r.get("Applied") != "Yes" and r.get("Status") not in ("Skipped", "Closed", "Rejected")


def as_dict(sheet, r, i=0):
    """One row in the shape the dashboard and desk.py use."""
    ab = r.get("Apply by")
    days = ((ab.date() if isinstance(ab, dt.datetime) else ab) - dt.date.today()).days if ab else None
    return {
        "id": row_id(r), "sheet": sheet, "idx": i, "company": r.get("Company"), "role": r.get("Role"),
        "location": r.get("Location"), "stipend": r.get("Stipend (₹/month)"), "min": r.get("Min ₹"), "max": r.get("Max ₹"),
        "duration": r.get("Duration"), "apply_by": _val(ab), "days_left": days, "posted": _val(r.get("Posted")),
        "posted_on": _val(r.get("Posted on")), "applicants": r.get("Applicants"), "fit": r.get("Fit"),
        "why": r.get("Why (fit notes)"), "caution": r.get("Caution"), "source": r.get("Source"),
        "applied": r.get("Applied") == "Yes", "status": r.get("Status"), "applied_on": _val(r.get("Applied on")),
        "notes": r.get("Notes"), "link": r.get("_link"), "resume": r.get("_resume"), "found": _found(r.get("Notes")),
        "todo": is_todo(r)}


def listings():
    wb = load_workbook(CFG["sheet"])
    return {sheet: [as_dict(sheet, r, i) for i, r in enumerate(read_sheet(tab(wb, sheet)))] for sheet in CFG["roles"]}


def find(key):
    """A row by id, or by a piece of its link. Returns (sheet, row dict) or raises LookupError."""
    hits = [r for rows in listings().values() for r in rows
            if r["id"] == key or (len(key) > 6 and r["link"] and key in r["link"])]
    if not hits:
        raise LookupError(f"No listing matches '{key}'.")
    if len(hits) > 1:
        raise LookupError(f"'{key}' matches {len(hits)} listings; use the id.")
    return hits[0]


def update_row(key, action, status=None, note=None):
    """action: applied | unapply | status | note. key: row id or link piece (must match exactly one listing)."""
    if action not in ("applied", "unapply", "status", "note"):
        raise ValueError("Action must be applied, unapply, status or note.")
    rid = find(key)["id"]  # refuses keys that match nothing or more than one listing
    with sheet_lock():
        wb = load_workbook(CFG["sheet"])
        for sheet in CFG["roles"]:
            ws = tab(wb, sheet)
            rows = read_sheet(ws)
            hit = next((r for r in rows if row_id(r) == rid), None)
            if not hit:
                continue
            if action == "status" and status == "Applied":
                action = "applied"
            if action == "applied":
                hit["Applied"], hit["Status"] = "Yes", "Applied"
                hit["Applied on"] = dt.datetime.combine(dt.date.today(), dt.time())
            elif action == "unapply":
                hit["Applied"], hit["Status"], hit["Applied on"] = "No", "To apply", None
            elif action == "status":
                if status not in STATUSES:
                    raise ValueError(f"Status must be one of: {', '.join(STATUSES)}")
                hit["Status"] = status
                if status == "To apply":
                    hit["Applied"], hit["Applied on"] = "No", None
            if note is not None and note != "":
                hit["Notes"] = note if action == "note" else (f"{hit['Notes']}. {note}" if hit.get("Notes") else note)
            elif action == "note":
                hit["Notes"] = note
            write_sheet(ws, rows)
            save(wb)
            return as_dict(sheet, hit)
    raise LookupError(f"No listing matches '{key}'. Reload and try again.")


def add_listing(b):
    """A listing found by hand (LinkedIn or anywhere), filed into the right sheet."""
    for k in ("url", "company", "role", "sheet", "location", "stipend", "apply_by", "posted_on", "note"):
        if b.get(k) is not None and not isinstance(b[k], str):
            raise ValueError(f"{k} must be text.")
    b = {k: (v[:2000] if isinstance(v, str) else v) for k, v in b.items()}
    url = canonical_url(b.get("url") or "")
    company, title = (b.get("company") or "").strip()[:120], (b.get("role") or "").strip()[:160]
    if not re.match(r"https?://", url):
        raise ValueError("Paste the full link to the posting, starting with https://")
    if not company or not title:
        raise ValueError("Company and role are both needed.")
    sheet = b.get("sheet") or classify(title, b.get("note") or "")
    if sheet not in CFG["roles"]:
        raise ValueError("Couldn't tell which sheet this belongs in from the role. Pick one.")
    with sheet_lock():
        wb = load_workbook(CFG["sheet"])
        for s in CFG["roles"]:
            for r in read_sheet(tab(wb, s)):
                if r.get("_link") == url:
                    raise ValueError(f"Already in the {s} sheet: {r['Company']}, {r['Role']}.")
        today = dt.datetime.combine(dt.date.today(), dt.time())
        apply_by = dt.datetime.strptime(b["apply_by"], "%Y-%m-%d") if b.get("apply_by") else None
        posted = dt.datetime.strptime(b["posted_on"], "%Y-%m-%d") if b.get("posted_on") else today
        host = re.sub(r"^www\.", "", url.split("/")[2])
        source = {"linkedin.com": "LinkedIn", "internshala.com": "Internshala", "wellfound.com": "Wellfound",
                  "in.indeed.com": "Indeed", "indeed.com": "Indeed"}.get(host, host)
        fit, why = fit_for(sheet, title + " " + (b.get("note") or ""))
        row = {"Company": company, "Role": title, "Location": (b.get("location") or "").strip(),
               "Stipend (₹/month)": (b.get("stipend") or "").strip() or "Not stated - confirm", "Apply by": apply_by,
               "Posted": f"{posted:%d %b %Y}", "Posted on": posted, "Fit": fit, "Why (fit notes)": why,
               "Caution": CFG["caution_text"] if is_caution(company) else "", "Source": f"{source} (added by you)",
               "Applied": "No", "Status": "To apply",
               "Notes": f"Found {dt.date.today():%d %b}" + (f". {b['note'].strip()}" if b.get("note") else ""),
               "_link": url, "_resume": os.path.relpath(CFG["resumes"][sheet], os.path.dirname(CFG["sheet"]))}
        ws = tab(wb, sheet)
        rows = read_sheet(ws)
        rows.insert(next((i for i, r in enumerate(rows) if r.get("Applied") == "Yes"), len(rows)), row)
        write_sheet(ws, rows)
        save(wb)
        return as_dict(sheet, row)


def merge_user_edits(rows, fresh_rows, dropped_links=()):
    """rows: what a long-running refresh wants to write. fresh_rows: the sheet as it is now.
    Keeps marks/notes made in the meantime, and rows added by hand in the meantime.
    dropped_links: rows the refresh closed (removed or marked Closed); those are left as the refresh decided."""
    now = {r.get("_link") or row_id(r): r for r in fresh_rows}
    mine = set()
    for r in rows:
        k = r.get("_link") or row_id(r)
        mine.add(k)
        f = now.get(k)
        if f and k not in dropped_links:  # rows this refresh closed keep the refresh's own status
            for field in USER_FIELDS:
                r[field] = f.get(field)
    extra = [f for k, f in now.items() if k not in mine and k not in dropped_links]
    return rows + extra
