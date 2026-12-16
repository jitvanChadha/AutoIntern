"""Internships from Hacker News (news.ycombinator.com), through HN's public Algolia search API.

Two places:
  - the monthly "Ask HN: Who is hiring?" thread (comments that mention interns), and
  - YC startups' own job posts on HN.
Kept only when the post is in India / Bangalore, or remote without a US/EU-only restriction.

  python hn.py      -> print what it finds
"""
import datetime as dt
import html as H
import json
import re
import sys
import time

from common import fetch

API = "https://hn.algolia.com/api/v1"
INTERN = re.compile(r"\bintern(s|ship|ships)?\b", re.I)
WHERE_OK = re.compile(r"\bindia\b|bangalore|bengaluru|\bblr\b", re.I)
REMOTE = re.compile(r"\bremote\b", re.I)
# "Remote (US)", "remote, US only", "US/Canada remote"... -> not open to someone in India
REMOTE_LIMITED = re.compile(r"remote\s*[\(\-–:,]?\s*(us|usa|u\.s\.|united states|north america|canada|eu|europe|uk|emea|americas|latam)\b"
                            r"|\b(us|usa|eu|uk|europe|north america)[\s-]*(only|based)\b|must (be|reside|live) in (the )?(us|usa|united states|eu|uk)"
                            r"|(us|u\.s\.) (work authori[sz]ation|citizens?)", re.I)
ONSITE = re.compile(r"\bon-?site\b|in[- ]person|hybrid|in office|in-office|relocat", re.I)
FULLY_REMOTE = re.compile(r"fully remote|100% remote|remote[- ]first|remote ok|remote-ok", re.I)
WORLDWIDE = re.compile(r"remote[^.\n|)]{0,20}(worldwide|anywhere|global|any time ?zone|all time ?zones|international)"
                       r"|(worldwide|anywhere|global(ly)?)[^.\n|]{0,20}remote", re.I)


def _json(url):
    f = fetch(url)
    try:
        return json.loads(f.html)
    except ValueError:
        return {}


def _text(html):
    t = re.sub(r"<p>", "\n", html or "")
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"[ \t]+", " ", H.unescape(t)).strip()


def location_fits(text):
    if WHERE_OK.search(text):
        return True
    if not REMOTE.search(text):
        return False
    if WORLDWIDE.search(text):
        return True
    if REMOTE_LIMITED.search(text):
        return False
    # "hybrid / onsite in Zurich, remote some days" is not remote for someone in India
    return not ONSITE.search(text) or bool(FULLY_REMOTE.search(text))
    return False


def _stipend(text):
    m = re.search(r"(₹|\brs\.?|\binr)\s?\d[\d,]*(\s?-\s?[\d,]+)?(\s?(k|lpa|/month|per month))?|\$\s?\d[\d,.]*k?(\s?-\s?\$?[\d,.]+k?)?(\s?(/hr|/hour|per hour|/month|/mo))?",
                  text, re.I)
    return m.group(0) if m else "Not stated - confirm"


def latest_hiring_thread():
    d = _json(f"{API}/search_by_date?tags=story,author_whoishiring&hitsPerPage=10")
    for h in d.get("hits", []):
        if (h.get("title") or "").lower().startswith("ask hn: who is hiring"):
            return h["objectID"], h["title"]
    return None, None


def who_is_hiring():
    story, title = latest_hiring_thread()
    if not story:
        return []
    d = _json(f"{API}/search?tags=comment,story_{story}&query=intern&hitsPerPage=200")
    out = []
    for h in d.get("hits", []):
        if str(h.get("parent_id")) != str(story):  # top-level job posts only, not replies
            continue
        text = _text(h.get("comment_text"))
        if not INTERN.search(text) or not location_fits(text):
            continue
        head = text.split("\n")[0]
        parts = [p.strip() for p in head.split("|") if p.strip()]
        company = parts[0][:80] if parts else (h.get("author") or "HN poster")
        role = next((p for p in parts[1:] if INTERN.search(p)), None) or next(
            (p for p in parts[1:] if re.search(r"engineer|developer|analyst|scien|secur", p, re.I)), "Internship (see post)")
        loc = next((p for p in parts[1:] if WHERE_OK.search(p) or REMOTE.search(p)), "Remote / see post")
        out.append({"title": role[:120], "company": company, "location": loc[:80], "stipend": _stipend(text),
                    "min": None, "max": None, "url": f"https://news.ycombinator.com/item?id={h['objectID']}",
                    "source": f"Hacker News ({title.replace('Ask HN: ', '')})", "skills": text[:2000],
                    "posted_on": dt.datetime.fromtimestamp(h["created_at_i"]).date()})
    return out


def yc_job_posts(days=45):
    since = int(time.time()) - days * 86400
    d = _json(f"{API}/search_by_date?tags=job&query=intern&numericFilters=created_at_i>{since}&hitsPerPage=100")
    out = []
    for h in d.get("hits", []):
        title = h.get("title") or ""
        text = title + " " + _text(h.get("story_text"))
        if not INTERN.search(text) or not location_fits(text):
            continue
        m = re.match(r"(.+?)\s*\((YC [^)]+)\)\s*(is hiring|hiring)?\s*(.*)", title, re.I)
        company = m.group(1).strip() if m else title.split(" is hiring")[0].strip()
        role = (m.group(4).strip() if m and m.group(4) else title)[:120] or title
        out.append({"title": role, "company": company, "location": "Remote / see post", "stipend": _stipend(text),
                    "min": None, "max": None, "url": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
                    "source": "Hacker News (YC job post)", "skills": text[:2000],
                    "posted_on": dt.datetime.fromtimestamp(h["created_at_i"]).date()})
    return out


def internships():
    return who_is_hiring() + yc_job_posts()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from common import classify
    story, title = latest_hiring_thread()
    print("Thread:", title, story)
    for j in internships():
        print(f"- [{classify(j['title'], j['skills']) or 'no sheet'}] {j['company']} | {j['title']} | {j['location']} | "
              f"{j['stipend']} | {j['posted_on']} | {j['url']}")
