"""Remote internships from job boards that publish a public JSON feed: RemoteOK, Jobicy and Himalayas.

Only internships open to candidates anywhere, or in India / Asia / APAC, are kept: most "remote" roles are
limited to the US or Europe. Requests go through common.fetch, which checks robots.txt first.

  python remote_boards.py      -> list what the boards have right now
"""
import datetime as dt
import json
import re

INTERN = re.compile(r"\b(intern|interns|internship|internships|trainee|apprentice|apprenticeship)\b", re.I)
OPEN = re.compile(r"worldwide|anywhere|global|international|india|asia|apac", re.I)
FEEDS = {"RemoteOK": ["https://remoteok.com/api"],
         "Jobicy": ["https://jobicy.com/api/v2/remote-jobs?count=100&tag=intern",
                    "https://jobicy.com/api/v2/remote-jobs?count=100&tag=internship"],
         "Himalayas": [f"https://himalayas.app/jobs/api?limit=20&offset={o}&q=intern" for o in (0, 20, 40)]}


def _open_to_india(loc):
    loc = re.sub(r"\s+", " ", (loc or "").replace(",", ", ")).strip(" ,")
    return (not loc or bool(OPEN.search(loc))), (loc or "Worldwide")


def _job(board, title, company, loc, url, posted_on, skills):
    if not INTERN.search(title or "") or not url:
        return None
    ok, where = _open_to_india(loc)
    if not ok:
        return None
    where = re.sub(r"(,\s*)+", ", ", where)
    return {"title": title.strip(), "company": (company or "").strip(), "location": f"Remote ({where})",
            "stipend": "Not stated - confirm", "min": None, "max": None, "url": url, "posted_on": posted_on,
            "source": f"Remote board ({board})", "skills": re.sub(r"<[^>]+>", " ", skills or "")[:2000]}


def _date(s):
    try:
        if isinstance(s, (int, float)):
            return dt.datetime.fromtimestamp(s).date()
        return dt.date.fromisoformat(str(s)[:10])
    except (ValueError, OverflowError, OSError):
        return None


def parse_remoteok(d):
    rows = d[1:] if isinstance(d, list) else []          # the first item is RemoteOK's legal notice
    return [j for j in (_job("RemoteOK", r.get("position"), r.get("company"), r.get("location"), r.get("url"),
                             _date(r.get("date")), " ".join(r.get("tags") or []) + " " + (r.get("description") or ""))
                        for r in rows if isinstance(r, dict)) if j]


def parse_jobicy(d):
    return [j for j in (_job("Jobicy", r.get("jobTitle"), r.get("companyName"), r.get("jobGeo"), r.get("url"),
                             _date(r.get("pubDate")), r.get("jobExcerpt"))
                        for r in (d or {}).get("jobs", [])) if j]


def parse_himalayas(d):
    return [j for j in (_job("Himalayas", r.get("title"), r.get("companyName"), ", ".join(r.get("locationRestrictions") or []),
                             r.get("applicationLink") or r.get("guid"), _date(r.get("pubDate")), r.get("excerpt"))
                        for r in (d or {}).get("jobs", [])) if j]


PARSERS = {"RemoteOK": parse_remoteok, "Jobicy": parse_jobicy, "Himalayas": parse_himalayas}


def _fetch_json(url):
    from common import fetch
    f = fetch(url)
    return json.loads(f.html) if f.status == 200 and f.html else None


def internships(fetch_json=_fetch_json, log=print):
    """Open internships from every board, deduplicated by company and title. A board that fails is skipped."""
    out, seen = [], set()
    for board, urls in FEEDS.items():
        n = 0
        for url in urls:
            try:
                jobs = PARSERS[board](fetch_json(url))
            except Exception as e:
                log(f"  ! remote board {board}: {type(e).__name__}")
                break
            for j in jobs:
                key = (j["company"].lower(), j["title"].lower())
                if key not in seen:
                    seen.add(key)
                    out.append(j)
                    n += 1
        log(f"  remote board {board}: {n} internships open to India")
    return out


if __name__ == "__main__":
    for j in internships():
        print(f"{j['source']:24} {j['posted_on']} | {j['company']} | {j['title']} | {j['location']} | {j['url']}")
