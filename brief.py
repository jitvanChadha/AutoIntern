"""The few lines of a posting that matter for applying: is it open, any fee, what the work is, skills asked
versus skills on your resume, who can apply, extra requirements. Used by the dashboard's Apply mode and by
desk.py, so nobody has to read the whole page.

Works for Internshala, Greenhouse and Hacker News postings. LinkedIn pages are never fetched (LinkedIn blocks
automated tools), and other sites just get a pointer to open the posting.
"""
import html as H
import json
import re

from common import CFG, FEE_RX, fetch


def _lines(block, limit, width=160):
    out = []
    for line in block.splitlines():
        line = re.sub(r"\s+", " ", line).strip(" .")
        if not line or line.lower().startswith(("earn certifications", "learn ")):
            continue
        out.append(line if len(line) <= width else line[:width - 1] + "…")
        if len(out) >= limit:
            break
    return out


def _section(t, start, ends):
    i = t.find(start)
    if i < 0:
        return ""
    j = min([k for k in (t.find(e, i + len(start)) for e in ends) if k > 0] or [len(t)])
    return t[i + len(start):j]


def _skill_check(sheet, asked):
    mine = [s.lower() for s in CFG["roles"].get(sheet, {}).get("skills", [])]
    have = [a for a in asked if any(m in a.lower() or a.lower() in m for m in mine)]
    gap = [a for a in asked if a not in have]
    return have, gap


def internshala(row):
    f = fetch(row["link"])
    t = f.text
    if f.status in (404, 410) or re.search(r"Applications are closed|no longer accepting", t, re.I):
        return {"open": False, "why": "Applications are closed."}
    head = t.split("About the")[0]
    work = _section(t, "About the", ["Skill(s) required", "Who can apply"])
    work = work.split("\n", 1)[1] if "\n" in work else work
    skills = _lines(_section(t, "Skill(s) required", ["Earn certifications", "Who can apply"]), 12, 40)
    who = _section(t, "Who can apply", ["Other requirements", "Perks", "Number of openings"])
    other = _section(t, "Other requirements", ["Perks", "Number of openings"])
    perks = _lines(_section(t, "Perks", ["Number of openings", "About "]), 6, 40)
    openings = re.search(r"Number of openings\s*\n\s*(\d+)", t)
    applicants = re.search(r"([\d,]+)\s+applicants", head)
    start = re.search(r"start[^\n]*?between ([^\n]+?)\s*$", who, re.M | re.I)
    duration = re.search(r"duration of ([^\n]+?)\s*$", who, re.M | re.I)
    body = t[t.find("About the"):t.find("Similar internships")] if "About the" in t else t
    have, gap = _skill_check(row["sheet"], skills)
    return {
        "open": True,
        "pro_only": "Apply with PRO" in t and "Apply now" not in head,
        "fee": bool(FEE_RX.search(body)),
        "work": _lines(work, 6),
        "skills_asked": skills, "skills_you_have": have, "skills_missing": gap,
        "start_window": start.group(1).strip() if start else None,
        "duration": duration.group(1).strip() if duration else row.get("duration"),
        "requirements": _lines(other, 6),
        "perks": perks,
        "openings": openings.group(1) if openings else None,
        "applicants": applicants.group(1) if applicants else row.get("applicants"),
        "questions": "Additional Questions" in t,
    }


def greenhouse(row):
    m = re.search(r"greenhouse\.io/([^/]+)/jobs/(\d+)", row["link"])
    if not m:
        return None
    f = fetch(f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs/{m.group(2)}?questions=true")
    if f.status in (404, 410):
        return {"open": False, "why": "The job is no longer on the company's board."}
    try:
        d = json.loads(f.html)
    except ValueError:
        return None
    text = re.sub(r"<[^>]+>", "\n", H.unescape(H.unescape(d.get("content", ""))))
    qs = [q.get("label") for q in d.get("questions", []) if q.get("required")]
    return {"open": True, "fee": False, "pro_only": False, "work": _lines(text, 8),
            "requirements": [], "questions": bool(qs), "required_questions": qs[:12]}


def hackernews(row):
    m = re.search(r"item\?id=(\d+)", row["link"])
    if not m:
        return None
    f = fetch(f"https://hn.algolia.com/api/v1/items/{m.group(1)}")
    try:
        d = json.loads(f.html)
    except ValueError:
        return None
    text = re.sub(r"<p>", "\n", d.get("text") or "")
    text = H.unescape(re.sub(r"<[^>]+>", " ", text))
    return {"open": True, "fee": False, "pro_only": False, "work": _lines(text, 10, 220), "requirements": [], "questions": False}


def brief(row):
    """row: a listing dict from sheet_ops. Returns a small dict; 'note' explains when nothing could be read."""
    link = row.get("link") or ""
    base = {"id": row["id"], "company": row["company"], "role": row["role"], "sheet": row["sheet"], "link": link,
            "stipend": row.get("stipend"), "apply_by": row.get("apply_by"), "caution": row.get("caution") or None}
    try:
        if "internshala.com" in link:
            d = internshala(row)
        elif "greenhouse.io" in link:
            d = greenhouse(row)
        elif "news.ycombinator.com" in link:
            d = hackernews(row)
        elif "linkedin.com" in link:
            d = {"note": "LinkedIn pages aren't fetched automatically. Open the posting in the browser."}
        else:
            d = {"note": "No reader for this site. Open the posting in the browser."}
    except Exception as e:
        d = {"note": f"Couldn't read the posting ({type(e).__name__}). Open it in the browser."}
    return {**base, **(d or {"note": "Couldn't read the posting. Open it in the browser."})}
