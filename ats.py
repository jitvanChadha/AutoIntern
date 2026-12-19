"""Company career boards through their applicant-tracking system's public job feed.

Idea taken from reverse-api-engineer: most career pages load jobs from an ATS that serves clean JSON with no login.
We only use the feeds these systems publish for job boards (Greenhouse, Lever, Ashby) and the public
search endpoint Workday career sites call. Every request checks robots.txt first.

  python ats.py detect <careers page url>      -> which ATS + board id (paste into config.json "company_boards")
  python ats.py test <ats> <id>                -> list the internships it finds
"""
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from common import CFG, fetch

sys.path.insert(0, str(Path(CFG["fetch_tool"]).parent))
try:
    import robots_check  # noqa: E402  (from ai-job-search/tools)
except ModuleNotFoundError:  # not installed yet: refuse requests rather than skip the robots.txt check
    robots_check = None

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def _get_json(url):
    f = fetch(url)
    try:
        return json.loads(f.html)
    except ValueError:
        return None


def _post_json(url, body):
    if robots_check is None:
        raise RuntimeError("ai-job-search isn't installed (fetch_tool in config.json); see the README's Quick start")
    ok, why = robots_check.gate(url)
    if ok != 0:
        raise PermissionError(f"robots.txt: {why}")
    time.sleep(random.uniform(*CFG["delay_seconds"]))
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


# ------------------------------------------------------------------ adapters -> list of {title, location, url, stipend}
def greenhouse(board):
    d = _get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs") or {}
    return [{"title": j["title"], "location": (j.get("location") or {}).get("name", ""), "url": j["absolute_url"],
             "stipend": "Not stated - confirm", "id": str(j["id"])} for j in d.get("jobs", [])]


def lever(company):
    d = _get_json(f"https://api.lever.co/v0/postings/{company}?mode=json") or []
    out = []
    for j in d if isinstance(d, list) else []:
        cat = j.get("categories") or {}
        sal = j.get("salaryRange") or {}
        stipend = (f"{sal.get('currency', '')} {sal.get('min')}-{sal.get('max')} /{sal.get('interval', '')}"
                   if sal.get("min") else "Not stated - confirm")
        out.append({"title": j["text"], "location": cat.get("location", "") + (" / " + j.get("workplaceType", "") if j.get("workplaceType") else ""),
                    "commitment": cat.get("commitment", ""), "url": j["hostedUrl"], "stipend": stipend, "id": j["id"]})
    return out


def ashby(org):
    """Reads the jobs embedded in the public board page (window.__appData). Ashby's posting API host publishes no
    robots.txt we can read, so the fetch tool refuses it; the board page itself is allowed."""
    html = fetch(f"https://jobs.ashbyhq.com/{org}").html
    i = html.find("window.__appData")
    if i < 0:
        return []
    try:
        d, _ = json.JSONDecoder().raw_decode(html, html.index("{", i))
    except ValueError:
        return []
    out = []
    for j in (d.get("jobBoard") or {}).get("jobPostings", []):
        locs = [j.get("locationName", "")] + [s.get("locationName", "") for s in j.get("secondaryLocations") or []]
        out.append({"title": j["title"], "location": " / ".join(filter(None, locs)) + f" ({j.get('workplaceType', '')})",
                    "commitment": j.get("employmentType", ""), "url": f"https://jobs.ashbyhq.com/{org}/{j['id']}",
                    "stipend": j.get("compensationTierSummary") or "Not stated - confirm", "id": j["id"]})
    return out


def workday(board):
    """board = 'host|tenant|site', e.g. 'speedcast.wd1.myworkdayjobs.com|speedcast|speedcastcareers'."""
    host, tenant, site = board.split("|")
    out, offset = [], 0
    while offset < 200:
        try:
            d = _post_json(f"https://{host}/wday/cxs/{tenant}/{site}/jobs",
                           {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": "intern"})
        except urllib.error.HTTPError as e:
            if e.code == 429:  # Workday rate-limits scripts; back off until the next daily run
                raise RuntimeError("Workday rate-limited this request (429); skipped until next run") from None
            raise
        posts = d.get("jobPostings", [])
        for j in posts:
            out.append({"title": j.get("title", ""), "location": j.get("locationsText", ""),
                        "url": f"https://{host}/{site}{j.get('externalPath', '')}", "stipend": "Not stated - confirm",
                        "id": j.get("externalPath", "")})
        offset += 20
        if len(posts) < 20:
            break
    return out


ADAPTERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby, "workday": workday}


def internships(ats, board, rows=None):
    """Intern roles in India / Bangalore / remote from one board (pass rows to skip fetching again)."""
    rows = ADAPTERS[ats](board) if rows is None else rows
    return [r for r in rows
            if re.search(r"\bintern(?:s|ship|ships)?\b", r["title"] + " " + r.get("commitment", ""), re.I)
            and re.search(r"india|bengaluru|bangalore|remote", r["location"], re.I)]


# ------------------------------------------------------------------ detector
PATTERNS = [
    ("greenhouse", r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([A-Za-z0-9_-]+)"),
    ("greenhouse", r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)"),
    ("lever", r"jobs\.lever\.co/([A-Za-z0-9_.-]+)"),
    ("lever", r"api\.lever\.co/v0/postings/([A-Za-z0-9_.-]+)"),
    ("ashby", r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)"),
    ("workday", r"([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)"),
]


def detect(url):
    """Find which ATS a careers page uses, from its URL first, then from its HTML."""
    for text in (url, fetch(url).html):
        for ats, rx in PATTERNS:
            m = re.search(rx, text)
            if not m:
                continue
            if ats == "workday":
                tenant, wd, site = m.groups()
                return ats, f"{tenant}.{wd}.myworkdayjobs.com|{tenant}|{site}"
            if m.group(1).lower() not in ("embed", "v1", "api"):
                return ats, m.group(1)
    return None, None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) >= 3 and sys.argv[1] == "detect":
        ats, board = detect(sys.argv[2])
        print(json.dumps({"ats": ats, "board": board}) if ats else "No known ATS found on that page.")
    elif len(sys.argv) >= 4 and sys.argv[1] == "test":
        allj = ADAPTERS[sys.argv[2]](sys.argv[3])
        ints = internships(sys.argv[2], sys.argv[3])
        print(f"{len(allj)} jobs on the board, {len(ints)} internships in India/remote")
        for r in ints:
            print(" -", r["title"], "|", r["location"], "|", r["stipend"], "|", r["url"])
    else:
        print(__doc__)
