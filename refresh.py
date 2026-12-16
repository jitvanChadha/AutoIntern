"""Daily refresh of Internships.xlsx.

  1. Find new paid internships (Internshala, Wellfound, company boards, Hacker News, LinkedIn alert emails) and file each one under
     the sheet its title belongs to (Cybersecurity, Data Analyst or Software Developer).
  2. Re-check rows you have not applied to yet; drop or mark the ones that closed.
  3. Add new rows with fit, caution and resume link.
  4. Write a report to reports/YYYY-MM-DD.md.

Never applies to anything. Usage:  python refresh.py [--dry-run] [--role "Cybersecurity"]
"""
import argparse
import datetime as dt
import functools
import os
import re
import sys

from openpyxl import load_workbook

import ats
import hn
import linkedin_mail
from sheet_ops import SheetBusy, merge_user_edits, sheet_lock

from common import (CFG, HERE, classify, fetch, fit_for, internshala_cards, internshala_detail, is_caution,
                    location_ok, nums, parse_apply_by, parse_posted, read_sheet, wellfound_internships, write_sheet)

sys.stdout.reconfigure(encoding="utf-8")
TODAY = dt.date.today()


_BOARDS = {}


def board_jobs(b, every=False):
    """Jobs from one company board (see ats.py), fetched once per run."""
    key = (b["ats"], b["board"])
    if key not in _BOARDS:
        _BOARDS[key] = ats.ADAPTERS[b["ats"]](b["board"])
    jobs = _BOARDS[key]
    return jobs if every else [j for j in jobs if re.search(r"intern", j["title"] + " " + j.get("commitment", ""), re.I)
                               and re.search(r"india|bengaluru|bangalore|remote", j["location"], re.I)]


def log(*a):
    print(*a, flush=True)


# Titles most tech roles don't want. Each is (pattern, a plain word it stands for). A role keeps a term when its own
# title words match that word, so a Marketing role still sees "Marketing Intern".
OFF_TOPIC_TERMS = [
    (r"business", "business"), (r"sales", "sales"), (r"marketing", "marketing"), (r"growth", "growth"), (r"hr\b", "hr"),
    (r"human resource", "human resource"), (r"recruit", "recruit"), (r"telecall", "telecaller"),
    (r"customer support", "customer support"), (r"content writ", "content writing"), (r"graphic", "graphic"),
    (r"video", "video"), (r"social media", "social media"), (r"operations executive", "operations executive"),
    (r"account", "accounts"), (r"data entry", "data entry"), (r"ceo office", "ceo office"), (r"founder", "founder"),
    (r"merchandis", "merchandising"), (r"\bgtm\b", "gtm"), (r"aeo", "aeo"), (r"geo specialist", "geo specialist"),
    (r"generalist", "generalist"), (r"product specialist", "product specialist"), (r"people partner", "people partner"),
    (r"customer success", "customer success"),
]
_NEVER = re.compile(r"(?!x)x")


@functools.lru_cache(maxsize=64)
def off_topic_for(relevant):
    """Off-topic titles for a role whose title words are the regex `relevant`."""
    try:
        rel = re.compile(relevant or _NEVER.pattern, re.I)
    except re.error:
        rel = _NEVER
    terms = [pat for pat, word in OFF_TOPIC_TERMS if not rel.search(word)]
    return re.compile("|".join(terms), re.I) if terms else _NEVER


def off_topic_everywhere(title):
    """True when no configured role wants this title (for sources that aren't tied to one role)."""
    return all(off_topic_for(rc.get("relevant", "")).search(title) for rc in CFG["roles"].values())


def find_new(role, known, applied_pairs, reposts):
    """Candidate listings for one role, filtered and not already in the sheet.
    applied_pairs: {(company, title)} you already applied to; re-posts of those are listed, not added."""
    rc = CFG["roles"][role]
    rel = re.compile(rc["relevant"], re.I)
    excl = re.compile(rc["exclude"], re.I) if rc.get("exclude") else None
    off = off_topic_for(rc["relevant"])
    found, seen = [], set(known)

    def keep(c):
        if off.search(c["title"]) or (excl and excl.search(c["title"])):
            return False
        if (c["company"].strip().lower(), c["title"].strip().lower()) in applied_pairs:
            if c["url"] not in seen:
                seen.add(c["url"])
                reposts.append(c)
            return False
        return True

    for cat in rc["internshala"]:
        try:
            cards = internshala_cards(cat)
        except Exception as e:  # keep going if one page fails
            log("  ! internshala", cat, e)
            continue
        for c in cards:
            n = nums(c["stipend"])
            if c["url"] in seen or not n or "/month" not in c["stipend"] or n[0] < CFG["min_stipend_per_month"]:
                continue
            if not location_ok(c["location"]) or not rel.search(c["title"] + " " + c["skills"]) or not keep(c):
                continue
            c["min"], c["max"] = n[0], n[-1]
            seen.add(c["url"])
            found.append(c)
        log(f"  internshala/{cat}: {len(cards)} cards")

    for path in rc.get("wellfound", []):
        try:
            jobs = wellfound_internships(path)
        except Exception as e:
            log("  ! wellfound", path, e)
            continue
        for j in jobs:
            if j["url"] in seen or not j["india"] or not j["min"] or j["min"] < CFG["min_stipend_per_month"]:
                continue
            if not rel.search(j["title"]) or not keep(j):
                continue
            seen.add(j["url"])
            found.append(j)
        log(f"  wellfound/{path}: {len(jobs)} internships")

    for b in CFG.get("company_boards", []):
        pattern = b["roles"].get(role)
        if not pattern:
            continue
        try:
            jobs = board_jobs(b)
        except Exception as e:
            log("  !", b["company"], b["ats"], e)
            continue
        for j in jobs:
            if j["url"] in seen or not re.search(pattern, j["title"], re.I) or not keep({**j, "company": b["company"]}):
                continue
            seen.add(j["url"])
            found.append({"title": j["title"], "company": b["company"], "location": j["location"], "stipend": j["stipend"],
                          "min": None, "max": None, "url": j["url"], "source": f"{b['company']} careers ({b['ats'].capitalize()})",
                          "skills": ""})
        log(f"  {b['ats']}/{b['company']}: {len(jobs)} internships")
    return found


def still_open(row):
    """True / False, or None when the site can't be checked automatically (LinkedIn, Indeed...)."""
    url = row.get("_link") or ""
    try:
        if "internshala.com" in url:
            d = internshala_detail(url)
            return not d["closed"]
        if "wellfound.com" in url:
            return fetch(url).status not in (404, 410)
        for b in CFG.get("company_boards", []):
            if b["board"].split("|")[0].lower() in url.lower():
                return any(j["url"] == url or (j["id"] and str(j["id"]) in url) for j in board_jobs(b, every=True))
    except Exception as e:
        log("  ! check failed", url, e)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="report only, do not change the sheet")
    ap.add_argument("--role", help="only this sheet, e.g. 'Cybersecurity'")
    ap.add_argument("--no-recheck", action="store_true", help="skip re-checking existing rows")
    args = ap.parse_args()

    wb = load_workbook(CFG["sheet"])
    sheet_dir = os.path.dirname(CFG["sheet"])
    report = [f"# Internship refresh, {TODAY:%d %b %Y}", ""]
    totals = {"new": 0, "closed": 0, "deadline": []}
    roles = [r for r in CFG["roles"] if not args.role or r == args.role]
    sheets = {role: read_sheet(wb[role]) for role in CFG["roles"]}
    # every link in any sheet, so a listing is never added to two sheets
    known = {r["_link"] for rows in sheets.values() for r in rows if r.get("_link")}
    applied_pairs = {(str(r["Company"]).strip().lower(), str(r["Role"]).strip().lower())
                     for rows in sheets.values() for r in rows if r.get("Applied") == "Yes"}

    # -- 1. re-check rows not applied yet
    closed_by = {}
    for role in roles:
        rows = sheets[role]
        log(f"== {role}: {len(rows)} rows in sheet")
        closed = []
        if not args.no_recheck:
            for r in rows:
                if r.get("Applied") == "Yes" or r.get("Status") in ("Skipped", "Closed"):
                    continue
                if still_open(r) is False:
                    closed.append(r)
                    log("  closed:", r["Company"], "|", r["Role"])
        if CFG["remove_closed_unapplied"]:
            sheets[role] = [r for r in rows if r not in closed]
        else:
            for r in closed:
                r["Status"], r["Notes"] = "Closed", f"Closed when checked {TODAY:%d %b}"
        closed_by[role] = closed

    # -- 2. collect candidates from every source, then file each under the sheet its title belongs to
    cands = {role: [] for role in CFG["roles"]}
    reposts = {role: [] for role in CFG["roles"]}
    seen = set(known)

    def place(c, searched_as=None):
        if c["url"] in seen:
            return
        seen.add(c["url"])
        dest = classify(c["title"], c.get("skills", "")) or searched_as
        if not dest:
            log("  no sheet fits:", c["company"], "|", c["title"])
            return
        if dest not in roles:
            log(f"  belongs in {dest} (not refreshed this run):", c["company"], "|", c["title"])
            return
        if dest != searched_as:
            c["moved_from"] = searched_as
        cands[dest].append(c)

    for role in roles:
        log(f"== searching for {role}")
        rp = []
        for c in find_new(role, known, applied_pairs, rp):
            place(c, role)
        reposts[role] += rp
    if CFG.get("hacker_news", True):
        try:
            hn_jobs = hn.internships()
            log(f"  hacker news: {len(hn_jobs)} internships open to India/remote")
            for c in hn_jobs:
                if off_topic_everywhere(c["title"]):
                    continue
                if (c["company"].strip().lower(), c["title"].strip().lower()) in applied_pairs:
                    continue
                place(c)
        except Exception as e:
            log("  ! hacker news", e)

    if linkedin_mail.configured():
        try:
            li_jobs = linkedin_mail.internships(days=3)
            log(f"  linkedin alert emails: {len(li_jobs)} internships")
            for c in li_jobs:
                if off_topic_everywhere(c["title"]) or (c["company"].strip().lower(), c["title"].strip().lower()) in applied_pairs:
                    continue
                place(c)
        except Exception as e:
            log("  ! linkedin alert emails:", type(e).__name__, str(e)[:200])
    else:
        log("  linkedin alert emails: not set up (see linkedin_mail.py)")

    # -- 3. vet and add, sheet by sheet
    final = {}
    for role in roles:
        ws, rows, closed = wb[role], sheets[role], closed_by[role]
        added = []
        for c in cands[role]:
            caution = is_caution(c["company"])
            row = {"Company": c["company"], "Role": c["title"], "Location": c["location"], "Stipend (₹/month)": c["stipend"],
                   "Min ₹": c.get("min"), "Max ₹": c.get("max"), "Duration": c.get("duration", ""), "Posted": c.get("posted", ""),
                   "Caution": CFG["caution_text"] if caution else "", "Source": c["source"], "Applied": "No", "Status": "To apply",
                   "Notes": f"Found {TODAY:%d %b}", "_link": c["url"],
                   "_resume": os.path.relpath(CFG["resumes"][role], sheet_dir)}
            if c["source"].startswith("LinkedIn"):
                row["Caution"] = ("From a LinkedIn alert email: stipend not shown, check it on the posting. " + row["Caution"]).strip()
            if c["source"].startswith("Hacker News"):
                row["Caution"] = ("Hacker News post: check it is open to candidates in India and that it is paid. "
                                  + row["Caution"]).strip()
            if c["source"] == "Internshala":
                d = internshala_detail(c["url"])
                if d["closed"] or d["pro_only"]:
                    continue
                if d["fee"]:
                    row["Caution"] = ("FEE MENTIONED on the posting - do not pay. " + row["Caution"]).strip()
                row["Apply by"] = parse_apply_by(d["apply_by"])
                row["Applicants"] = int(d["applicants"].replace(",", "")) if d["applicants"] else None
            posted_on = c.get("posted_on") or parse_posted(c.get("posted"), TODAY)
            row["Posted on"] = dt.datetime.combine(posted_on, dt.time()) if posted_on else None
            if not row["Posted"] and posted_on:
                row["Posted"] = f"{posted_on:%d %b %Y}"
            row["Fit"], row["Why (fit notes)"] = fit_for(role, c["title"] + " " + c.get("skills", ""))
            if row["Fit"] == "Low" and c["source"] == "Internshala":
                log("  skipped (low fit):", row["Company"], "|", row["Role"])
                continue
            if c.get("moved_from"):
                row["Notes"] += f" (found in the {c['moved_from']} search, filed here by its title)"
            added.append(row)
            log("  new:", role, "|", row["Company"], "|", row["Role"], "|", row["Stipend (₹/month)"], "|", row["Fit"])

        rows += added
        # keep: not-applied first by fit then deadline, applied rows after
        rank = {"High": 0, "Medium": 1, "Low": 2}
        rows.sort(key=lambda r: (r.get("Applied") == "Yes", rank.get(r.get("Fit"), 3),
                                 r.get("Apply by") or dt.datetime(2099, 1, 1)))
        final[role] = rows

        # -- report section
        soon = [r for r in rows if r.get("Applied") != "Yes" and r.get("Apply by")
                and 0 <= (r["Apply by"].date() - TODAY).days <= 5]
        totals["new"] += len(added)
        totals["closed"] += len(closed)
        totals["deadline"] += soon
        report += [f"## {role}", f"- New: **{len(added)}**   Closed/removed: **{len(closed)}**   "
                   f"Still to apply: **{sum(1 for r in rows if r.get('Applied') != 'Yes' and r.get('Status') not in ('Skipped', 'Closed'))}**"]
        for r in added:
            flag = " ⚠ " + ("fee mentioned" if "FEE" in (r["Caution"] or "") else "check post" if "Hacker News" in (r["Caution"] or "")
                            else "mass-posted") if r["Caution"] else ""
            report.append(f"  - NEW [{r['Fit']}] {r['Company']} | {r['Role']} | {r['Stipend (₹/month)']}{flag} | {r['_link']}")
        for r in closed:
            report.append(f"  - closed: {r['Company']} | {r['Role']}")
        for c in reposts[role]:
            report.append(f"  - re-posted (you already applied, not added): {c['company']} | {c['title']} | {c['url']}")
        report.append("")

    if totals["deadline"]:
        report += ["## Closing in the next 5 days"] + [
            f"- {r['Company']} | {r['Role']} | {r['Apply by']:%d %b}" for r in totals["deadline"]] + [""]
    report.insert(1, f"**{totals['new']} new**, **{totals['closed']} closed**, "
                     f"**{len(totals['deadline'])} closing within 5 days**." + ("  (dry run: sheet not changed)" if args.dry_run else ""))

    if not args.dry_run:
        # this run took minutes: reload the sheet and keep anything marked or added by hand meanwhile
        try:
            with sheet_lock(wait=120):
                wb2 = load_workbook(CFG["sheet"])
                for role, rows in final.items():
                    dropped = {r.get("_link") for r in closed_by[role] if r.get("_link")}
                    write_sheet(wb2[role], merge_user_edits(rows, read_sheet(wb2[role]), dropped))
                wb2.save(CFG["sheet"])
        except SheetBusy as e:
            report.insert(2, f"\n**{e} The sheet was NOT updated this run.**\n")
            log("!", e)
        except PermissionError:
            report.insert(2, "\n**The sheet was open in Excel, so it was NOT updated. Close it and run again.**\n")
            log("! sheet is open in Excel; not saved")

    rdir = HERE / CFG["reports_dir"]
    rdir.mkdir(exist_ok=True)
    # previews and one-sheet runs get their own file; a second full run the same day is added below the first
    name = f"{TODAY:%Y-%m-%d}"
    if args.role:
        name += "-" + re.sub(r"[^a-z]+", "-", args.role.lower()).strip("-")
    if args.dry_run:
        name += "-preview"
    path = rdir / f"{name}.md"
    text = "\n".join(report)
    if path.exists() and not args.dry_run:
        text = path.read_text(encoding="utf-8").rstrip() + f"\n\n---\n\n# Later run, {dt.datetime.now():%H:%M}\n" + \
            "\n".join(report[1:])
    path.write_text(text, encoding="utf-8")
    log("\n".join(report))


if __name__ == "__main__":
    main()
