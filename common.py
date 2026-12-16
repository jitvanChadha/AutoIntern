"""Shared helpers: config, polite fetching, site parsers, and safe sheet I/O."""
import copy
import functools
import datetime as dt
import html as H
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import setup_cfg  # noqa: E402

HERE = Path(__file__).resolve().parent

# First run on a fresh clone: start from the example files (your own copies are git-ignored).
for _name in ("config.json", "answers.json"):
    _mine, _example = HERE / _name, HERE / _name.replace(".json", ".example.json")
    if not _mine.exists() and _example.exists():
        _mine.write_text(_example.read_text(encoding="utf-8"), encoding="utf-8")

CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
if os.environ.get("DESK_SHEET"):  # testing: point every tool at a copy of the sheet
    CFG["sheet"] = os.environ["DESK_SHEET"]


def _here(p):
    """Paths in config.json may be absolute or relative to this folder."""
    return str(p if Path(p).is_absolute() else (HERE / p).resolve())


def resolve_paths(cfg):
    cfg["sheet"] = _here(cfg["sheet"])
    cfg["fetch_tool"] = _here(cfg["fetch_tool"])
    cfg["resumes"] = {k: _here(v) for k, v in cfg.get("resumes", {}).items()}
    return cfg


resolve_paths(CFG)

HEAD = ["#", "Company", "Role", "Location", "Stipend (₹/month)", "Min ₹", "Max ₹", "Duration", "Apply by", "Days left",
        "Posted", "Applicants", "Fit", "Why (fit notes)", "Caution", "Resume to use", "Link", "Source", "Applied", "Status",
        "Applied on", "Notes", "Posted on"]
MON = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def tab(wb, role):
    """The role's tab in an open workbook, matched without regard to case (Excel's rule); added, header row only,
    if the role has none yet. Tabs of removed roles are never touched."""
    for name in wb.sheetnames:
        if name.lower() == role.lower():
            return wb[name]
    from openpyxl.styles import Font
    ws = wb.create_sheet(role[:31])
    ws.append(HEAD)
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    return ws


def ensure_sheet():
    """Create the workbook, one tab per role, if it doesn't exist yet. An existing one is left alone: new roles'
    tabs are added by whatever writes to the sheet next (tab())."""
    path = Path(CFG["sheet"])
    if path.exists():
        return
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for role in CFG["roles"]:
        tab(wb, role)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


ensure_sheet()


# ---------------------------------------------------------------- fetching
class Fetched:
    def __init__(self, status, html):
        self.status, self.html = status, html or ""

    @property
    def text(self):
        t = re.sub(r"<script.*?</script>|<style.*?</style>", "", self.html, flags=re.S)
        t = H.unescape(re.sub(r"<[^>]+>", "\n", t))
        return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t))


def fetch(url, polite=True):
    """GET through ai-job-search's fetch_page.py (enforces robots.txt, browser headers, size limits)."""
    if polite:
        time.sleep(random.uniform(*CFG["delay_seconds"]))
    # python.exe (not pythonw) in a hidden console, so curl inside fetch_page never flashes a window
    if not Path(CFG["fetch_tool"]).exists():
        raise FileNotFoundError(f"fetch_page.py not found at {CFG['fetch_tool']}: clone ai-job-search next to this folder "
                                "or set fetch_tool in config.json (see the README's Quick start)")
    py = sys.executable.replace("pythonw.exe", "python.exe")
    r = subprocess.run([py, CFG["fetch_tool"], url], capture_output=True, text=True, encoding="utf-8", errors="ignore",
                       timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = r.stdout + r.stderr
    st = re.search(r"HTTP (\d+)", out)
    saved = re.search(r"saved=(\S+)", out)
    html = Path(saved.group(1)).read_text(encoding="utf-8", errors="ignore") if saved else ""
    return Fetched(int(st.group(1)) if st else 0, html)


# ---------------------------------------------------------------- helpers
def nums(s):
    return [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", s or "")]


def parse_apply_by(s):
    m = re.match(r"(\d+)\s+(\w{3})'\s*(\d{2})", s or "")
    return dt.datetime(2000 + int(m.group(3)), MON[m.group(2)], int(m.group(1))) if m else None


def location_ok(loc):
    loc = (loc or "").lower()
    return any(k in loc for k in CFG["locations"])


def fit_for(role, text):
    t = (text or "").lower()
    hits = [s for s in CFG["roles"][role]["skills"] if s in t]
    level = "High" if len(hits) >= 3 else "Medium" if hits else "Low"
    return level, ("Matches: " + ", ".join(hits)) if hits else "Few listed skills match your resume"


def parse_posted(text, base):
    """Turn 'Posted' text ('3 days ago', 'Just now', 'Updated 27 Nov 2026', a date) into a date, counted back from base."""
    if isinstance(text, dt.datetime):
        return text.date()
    if isinstance(text, dt.date):
        return text
    t = str(text or "").lower()
    if not t:
        return None
    m = re.search(r"(\d{1,2})\s+([a-z]{3})[a-z]*\s+(\d{4})", t)
    if m and m.group(2).title() in MON:
        return dt.date(int(m.group(3)), MON[m.group(2).title()], int(m.group(1)))
    if re.search(r"just now|today|few hours|\d+\s*hours?\s+ago|minute", t):
        return base
    m = re.search(r"(\d+)\+?\s*(day|week|month)", t)
    if m:
        return base - dt.timedelta(days=int(m.group(1)) * {"day": 1, "week": 7, "month": 30}[m.group(2)])
    if "yesterday" in t:
        return base - dt.timedelta(days=1)
    return None


# Titles most tech roles don't want. A role keeps a term when one of its own title words matches it,
# so a Marketing role still sees "Marketing Intern" while Data Analyst still drops "Data Entry".
OFF_TOPIC_TERMS = [
    r"business", r"sales", r"marketing", r"growth", r"hr\b", r"human resource", r"recruit", r"telecall",
    r"customer support", r"content writ", r"graphic", r"video", r"social media", r"operations executive", r"account",
    r"data entry", r"ceo office", r"founder", r"merchandis", r"\bgtm\b", r"aeo", r"geo specialist", r"generalist",
    r"product specialist", r"people partner", r"customer success",
]
_NEVER = re.compile(r"(?!x)x")


@functools.lru_cache(maxsize=64)
def off_topic_for(relevant):
    """Off-topic titles for a role whose title words are the regex `relevant`."""
    words = [setup_cfg.display_word(p).lower() for p in setup_cfg.words_from_rx(relevant)]
    terms = [t for t in OFF_TOPIC_TERMS if not any(re.search(t, w, re.I) for w in words)]
    return re.compile("|".join(terms), re.I) if terms else _NEVER


def classify(title, extra=""):
    """Which sheet a listing belongs to, from its title: the first role whose 'title_rule' matches (config order
    Cybersecurity, Data Analyst, Software Developer). Falls back to skill overlap; None if nothing fits."""
    rules = [r for r in CFG.get("classify_order", list(CFG["roles"])) if r in CFG["roles"]
             and not off_topic_for(CFG["roles"][r].get("relevant", "")).search(title)]
    if not rules:
        return None
    for role in rules:
        rx = CFG["roles"][role].get("title_rule")
        if rx and re.search(rx, title, re.I):
            return role
    text = (title + " " + extra).lower()
    scores = {role: sum(1 for k in CFG["roles"][role]["skills"] if k in text) for role in rules}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 2 else None


def is_caution(company):
    c = (company or "").lower()
    return any(k in c for k in CFG["caution_companies"])


# ---------------------------------------------------------------- Internshala
def internshala_cards(category):
    """Listing cards from one Internshala category page."""
    page = fetch(f"https://internshala.com/internships/{category}/")
    out = []
    for p in re.split(r'<div class="container-fluid individual_internship', page.html)[1:]:
        href = re.search(r"data-href='([^']+)'", p)
        if not href:
            continue
        g = lambda pat: (lambda m: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip() if m else "")(re.search(pat, p, re.S))
        out.append({
            "title": g(r'class="job-title-href"[^>]*>(.*?)</a>'),
            "company": g(r'<p class="company-name">(.*?)</p>'),
            "location": g(r'class="row-1-item locations">(.*?)</div>'),
            "stipend": g(r"<span class='stipend'>(.*?)</span>"),
            "duration": g(r'ic-16-calendar"></i>\s*<span>(.*?)</span>'),
            "posted": g(r'(\d+\s+(?:day|week|month)s?\s+ago|Just now|Today)'),
            "skills": ", ".join(re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<div class='job_skill'>(.*?)</div>", p)),
            "url": "https://internshala.com" + href.group(1),
            "source": "Internshala",
        })
    return out


FEE_RX = re.compile(r"(registration|training|course|security|enrol+ment)\s+(fee|charges|deposit)|pay\s+(a|the)\s+fee", re.I)


def internshala_detail(url):
    """Status of one posting: closed / pro_only / fee flag / apply-by / applicants."""
    f = fetch(url)
    t = f.text
    head = t.split("About the")[0] if "About the" in t else t
    m = re.search(r"APPLY BY\s*\n\s*([^\n]+)", head)
    a = re.search(r"([\d,]+)\s+applicants", head)
    body = t[t.find("About the"):t.find("Similar internships")] if "About the" in t else ""
    return {
        "http": f.status,
        "closed": f.status in (404, 410) or bool(re.search(r"Applications are closed|no longer accepting", t, re.I)),
        "pro_only": "Apply with PRO" in t and "Apply now" not in head,
        "fee": bool(FEE_RX.search(body)),
        "apply_by": m.group(1).strip() if m else "",
        "applicants": a.group(1) if a else "",
    }


# ---------------------------------------------------------------- Wellfound
def wellfound_internships(path):
    f = fetch(f"https://wellfound.com/{path}")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', f.html, re.S)
    if not m:
        return []
    ap = json.loads(m.group(1))["props"]["pageProps"].get("apolloState", {}).get("data", {})
    owner = {ref["__ref"]: v.get("name") for v in ap.values() if v.get("__typename") == "StartupResult"
             for ref in v.get("highlightedJobListings", [])}
    out = []
    for k, v in ap.items():
        if v.get("__typename") != "JobListingSearchResult" or v.get("jobType") != "internship":
            continue
        locs = ", ".join(v.get("locationNames") or [])
        remote = ", ".join(v.get("acceptedRemoteLocationNames") or [])
        india = bool(re.search(r"bengaluru|bangalore|india", (locs + " " + remote).lower())) or (v.get("remote") and not remote)
        comp = v.get("compensation") or ""
        lakhs = re.findall(r"₹([\d.]+)L", comp)
        monthly = [int(float(x) * 100000 / 12) for x in lakhs] if lakhs else [n for n in nums(comp) if n >= 1000]
        out.append({"title": v["title"], "company": owner.get(k, ""), "location": (locs or "Remote") + (" (remote)" if v.get("remote") else ""),
                    "stipend": comp or "Not stated", "min": monthly[0] if monthly else None, "max": monthly[-1] if monthly else None,
                    "india": india, "url": f"https://wellfound.com/jobs/{v['id']}-{v['slug']}", "source": "Wellfound", "skills": ""})
    return out


# ---------------------------------------------------------------- Greenhouse
def greenhouse_jobs(board):
    f = fetch(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs")
    try:
        return json.loads(f.html).get("jobs", [])
    except ValueError:
        return []


# ---------------------------------------------------------------- sheet I/O (rewrite-based, links never drift)
def read_sheet(ws):
    """Rows as dicts of values, plus '_link' and '_resume' hyperlink targets."""
    h = {c.value: c.column for c in ws[1]}
    rows = []
    for r in range(2, ws.max_row + 1):
        if not ws.cell(r, h["Company"]).value:
            continue
        d = {k: ws.cell(r, c).value for k, c in h.items()}
        lk, rs = ws.cell(r, h["Link"]).hyperlink, ws.cell(r, h["Resume to use"]).hyperlink
        d["_link"] = lk.target if lk else None
        d["_resume"] = rs.target if rs else None
        rows.append(d)
    return rows


def write_sheet(ws, rows):
    """Replace all data rows, copying styles from row 2 and rebuilding links and formulas."""
    h = {c.value: c.column for c in ws[1]}
    style = [(copy.copy(ws.cell(2, c).font), copy.copy(ws.cell(2, c).alignment), copy.copy(ws.cell(2, c).border),
              ws.cell(2, c).number_format) for c in range(1, len(HEAD) + 1)]
    for r in range(2, max(ws.max_row, len(rows) + 1) + 1):
        for c in range(1, len(HEAD) + 1):
            cell = ws.cell(r, c)
            cell.value, cell.hyperlink = None, None
    apply_col = ws.cell(1, h["Apply by"]).column_letter
    for i, d in enumerate(rows, start=2):
        for k in HEAD:
            if k in d:
                cell = ws.cell(i, h[k])
                cell.value = d[k]
                if isinstance(d[k], str) and d[k].startswith("="):
                    cell.data_type = "s"  # text from a posting or a form, never a live formula
        ws.cell(i, h["#"]).value = i - 1
        ws.cell(i, h["Days left"]).value = f'=IF({apply_col}{i}="","",{apply_col}{i}-TODAY())'
        for c in range(1, len(HEAD) + 1):
            cell = ws.cell(i, c)
            cell.font, cell.alignment, cell.border, cell.number_format = (copy.copy(style[c - 1][0]), copy.copy(style[c - 1][1]),
                                                                           copy.copy(style[c - 1][2]), style[c - 1][3])
        if d.get("_link"):
            ws.cell(i, h["Link"]).hyperlink = d["_link"]
            ws.cell(i, h["Link"]).value = "Open posting"
        if d.get("_resume"):
            ws.cell(i, h["Resume to use"]).hyperlink = d["_resume"]
            ws.cell(i, h["Resume to use"]).value = "Open resume"
