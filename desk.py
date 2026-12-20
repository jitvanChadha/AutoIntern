"""desk.py: AutoIntern in one small command tool. Short output on purpose (cheap for Claude to read).

  python desk.py status                         counts per sheet, closing soon, last refresh
  python desk.py next [-s cyb|da|swe] [-n 8] [--sort posted|fit|deadline]
                                                what to apply to next, one line each, with ids
  python desk.py show <id>                      every field of one listing
  python desk.py brief <id>                     the posting's essentials: open? fee? work, skills vs yours, requirements
  python desk.py mark <id> applied|skipped|interview|offer|rejected|closed|todo ["note"] [--no-reach]
                                                applied also looks for a recruiter email and saves a draft
  python desk.py reach <id> | reach <id> show | reach <id> send (shows it) | reach <id> approve | reach <id> sent | reach status
  python desk.py mailout                          send every approved email (runs daily at 9:00 IST)
  python desk.py reach <id> note <FirstName> | reach <id> referral "<Full Name>" <profile url>
                                                recruiter email now / mark it sent / list them all
  python desk.py note <id> "text"               replace the notes
  python desk.py add <url> "<company>" "<role>" [-s sheet] [--location ..] [--stipend ..] [--apply-by YYYY-MM-DD]
  python desk.py answers [key]                  saved answers for application forms
  python desk.py resume <sheet>                 path of the resume to upload
  python desk.py refresh [-s sheet] [--preview] [--new-only]
                                                search now; prints only the summary
  python desk.py report [YYYY-MM-DD]            summary of a refresh report (default: latest)

<id> is the 6-character id shown by `next` (a piece of the posting link works too).
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from common import CFG  # noqa: E402
import recruiter  # noqa: E402
import setup_cfg  # noqa: E402
import sheet_ops  # noqa: E402

SHORT = setup_cfg.shortcuts(list(CFG["roles"]))
ABBR = {r: next((k.upper() for k, v in SHORT.items() if v == r and len(k) <= 4), r[:3].upper()) for r in CFG["roles"]}
MARKS = {"applied": ("applied", None), "skipped": ("status", "Skipped"), "skip": ("status", "Skipped"),
         "interview": ("status", "Interview"), "offer": ("status", "Offer"), "rejected": ("status", "Rejected"),
         "closed": ("status", "Closed"), "todo": ("unapply", None)}


def sheet_name(s):
    if not s:
        return None
    name = SHORT.get(s.strip().lower(), s)
    if name not in CFG["roles"]:
        sys.exit(f"Unknown sheet '{s}'. Use one of: " + ", ".join(sorted(k for k in SHORT if " " not in k)))
    return name


def short_date(iso):
    if not iso:
        return "-"
    y, m, d = iso.split("-")
    return f"{int(d)} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(m)-1]}"


def line(r):
    flags = []
    if r.get("caution"):
        c = r["caution"]
        flags.append("FEE" if "FEE" in c else "HN-check" if "Hacker News" in c else "LI-email" if "LinkedIn alert" in c else "flagged")
    if r.get("days_left") is not None and 0 <= r["days_left"] <= 5:
        flags.append(f"closes in {r['days_left']}d")
    return (f"{r['id']} {ABBR.get(r['sheet'], r['sheet'][:3].upper()):<3} {str(r.get('fit') or '-'):<6} {r['company'][:28]} | {r['role'][:40]} | "
            f"{str(r.get('stipend') or '-')[:24]} | by {short_date(r.get('apply_by'))} | posted {short_date(r.get('posted_on'))}"
            + (f" | {', '.join(flags)}" if flags else ""))


def cmd_status(a):
    data = sheet_ops.listings()
    for s, rows in data.items():
        todo = [r for r in rows if r["todo"]]
        soon = [r for r in todo if r["days_left"] is not None and 0 <= r["days_left"] <= 5]
        print(f"{s}: {len(todo)} to apply, {sum(r['applied'] for r in rows)} applied, {len(soon)} closing in 5 days")
    reps = sorted((HERE / CFG.get("reports_dir", "reports")).glob("*.md"))
    if reps:
        print("latest report:", reps[-1].stem)


def cmd_next(a):
    if a.n < 1:
        sys.exit("-n must be 1 or more.")
    data = sheet_ops.listings()
    s = sheet_name(a.sheet)
    rows = [r for name, rr in data.items() if not s or name == s for r in rr if r["todo"]]
    if not a.flagged:
        rows = [r for r in rows if not (r.get("caution") and "Mass-posted" in r["caution"])]
    rank = {"High": 0, "Medium": 1, "Low": 2}
    dl = lambda r: r["days_left"] if r["days_left"] is not None and r["days_left"] >= 0 else 999  # noqa: E731
    key = {"posted": lambda r: (-(int(r["posted_on"].replace("-", "")) if r["posted_on"] else 0), rank.get(r["fit"], 3)),
           "fit": lambda r: (rank.get(r["fit"], 3), dl(r)),
           "deadline": lambda r: (dl(r), rank.get(r["fit"], 3))}[a.sort]
    rows.sort(key=key)
    total = len(rows)
    for r in rows[: a.n]:
        print(line(r))
    hidden = sum(1 for name, rr in data.items() if not s or name == s for r in rr
                 if r["todo"] and r.get("caution") and "Mass-posted" in r["caution"])
    print(f"({min(a.n, total)} of {total} shown" + (f"; {hidden} mass-posted companies hidden, add --flagged" if hidden and not a.flagged else "") + ")")


def cmd_show(a):
    r = sheet_ops.find(a.id)
    keep = ["id", "sheet", "company", "role", "location", "stipend", "duration", "apply_by", "posted_on", "applicants", "fit",
            "why", "caution", "source", "status", "applied_on", "notes", "link"]
    for k in keep:
        if r.get(k) not in (None, ""):
            print(f"{k}: {r[k]}")
    print("resume:", CFG["resumes"][r["sheet"]])


def cmd_brief(a):
    from brief import brief
    b = brief(sheet_ops.find(a.id))
    if a.json:
        print(json.dumps(b, ensure_ascii=False))
        return
    print(f"{b['id']} {b['company']} | {b['role']} | {b.get('stipend')} | apply by {short_date(b.get('apply_by'))}")
    if b.get("note"):
        print(b["note"])
        print("link:", b["link"])
        return
    if not b.get("open", True):
        print("CLOSED:", b.get("why"))
        return
    warn = [w for w, on in (("FEE mentioned", b.get("fee")), ("PRO-only", b.get("pro_only"))) if on]
    if b.get("caution"):
        warn.append(b["caution"][:90])
    if warn:
        print("WARN:", "; ".join(warn))
    for k, label in (("start_window", "start"), ("duration", "duration"), ("openings", "openings"), ("applicants", "applicants")):
        if b.get(k):
            print(f"{label}: {b[k]}")
    if b.get("skills_asked"):
        print("skills you have:", ", ".join(b["skills_you_have"]) or "-")
        print("skills missing:", ", ".join(b["skills_missing"]) or "-")
    for k, label in (("work", "work"), ("requirements", "requires")):
        for i, l in enumerate(b.get(k) or []):
            print(f"{label if i == 0 else ' ' * len(label)}: {l}")
    if b.get("required_questions"):
        print("form asks:", "; ".join(b["required_questions"]))
    elif b.get("questions"):
        print("form has extra questions")
    print("link:", b["link"])


def cmd_mark(a):
    action, status = MARKS.get(a.what.lower(), (None, None))
    if not action:
        sys.exit(f"Mark as one of: {', '.join(MARKS)}")
    r = sheet_ops.update_row(a.id, action, status, " ".join(a.note) if a.note else None)
    print(f"{r['id']} {r['company']} | {r['role']} -> {r['status']}")
    rs = setup_cfg.recruiter_settings(CFG)
    if action == "applied" and rs["enabled"] and rs["auto_on_apply"] and not a.no_reach:
        run_reach(r)


def run_reach(row):
    try:
        print(recruiter.describe(recruiter.reach(row)))
    except Exception as e:  # never let the extra step spoil the mark itself
        print(f"Recruiter: skipped ({type(e).__name__}: {e})")


def cmd_reach(a):
    if a.id == "status":
        store = recruiter.load_store()
        if recruiter.check_sent(store, recruiter._settings()):
            recruiter.save_store(store)
        for rid, e in store.items():
            print(f"{rid} {e.get('company')} | {recruiter.describe(e)}")
        if not store:
            print("No recruiter emails yet.")
    elif a.what == "sent":
        e = recruiter.mark_sent(a.id)
        print(f"{a.id} {e.get('company')} | {recruiter.describe(e)}")
    elif a.what in ("show", "send"):
        v = recruiter.preview(a.id)
        print(f"To: {v['to']}\nSubject: {v['subject']}\nAttached: {', '.join(v['attachments']) or 'nothing'}\n\n{v['body']}")
        if a.what == "send":
            if not a.yes:
                print("\nNot sent. Show this to Jitvan; after their OK run: desk.py reach", a.id, "approve"
                      "\n(approved emails go out at 9:00 IST; send --yes sends now, only if Jitvan asks for that)")
                return
            e = recruiter.send(a.id)
            print(f"\nSent from {recruiter._settings()['GMAIL_ADDRESS']} at {e['sent_at']}.")
    elif a.what == "approve":
        e = recruiter.approve(a.id)
        print(f"{a.id} {e.get('company')} | {recruiter.describe(e)}")
    elif a.what == "note":
        row, first = sheet_ops.find(a.id), (a.extra[0] if a.extra else "there")
        from brief import brief as _brief
        print("Connection note (max 200):\n" + recruiter.referral_note(row, recruiter._answers(), first))
        m = recruiter.referral_message(row, _brief(row) or {}, recruiter._answers(), first)
        print("\nAfter they accept, message (attach the resume):\n" + m["body"])
        print("\nResume:", recruiter._resume(row) or "not found")
    elif a.what == "referral":
        if len(a.extra) < 2:
            raise SystemExit('Usage: desk.py reach <id> referral "<Full Name>" <linkedin profile url>')
        e = recruiter.log_referral(sheet_ops.find(a.id), a.extra[0], a.extra[1])
        print(f"{a.id} {e.get('company')} | {recruiter.describe(e)}")
    else:
        run_reach(sheet_ops.find(a.id))


def cmd_mailout(a):
    """The 9:00 IST run: send every approved recruiter email."""
    done = recruiter.send_approved()
    for r in done:
        print(f"{r['id']} {r['company']} -> {r['to']}: " + ("sent" if r["ok"] else f"NOT sent ({r['why']})"))
    if not done:
        print("Nothing approved to send.")


def cmd_note(a):
    r = sheet_ops.update_row(a.id, "note", note=" ".join(a.text))
    print(f"{r['id']} note saved")


def cmd_add(a):
    r = sheet_ops.add_listing({"url": a.url, "company": a.company, "role": a.role, "sheet": sheet_name(a.sheet),
                               "location": a.location, "stipend": a.stipend, "apply_by": a.apply_by, "note": a.note})
    print(f"added {r['id']} to {r['sheet']} ({r['fit']} fit)")


def cmd_answers(a):
    d = json.loads((HERE / "answers.json").read_text(encoding="utf-8"))
    hits = [x for x in d["answers"] if not a.key or a.key.lower() in (x["key"] + " " + x["label"]).lower()]
    for x in hits:
        print(f"{x['key']}: {x['answer']}")
    if not hits:
        print(f"No saved answer for '{a.key}'. Ask the user; keys: {', '.join(x['key'] for x in d['answers'])}")
    if not a.key:
        print("facts:", " ".join(d["facts"]))
        print("always ask the user:", "; ".join(d["always_ask"]))


def cmd_resume(a):
    print(CFG["resumes"][sheet_name(a.sheet)])


def report_summary(path, full=False):
    text = path.read_text(encoding="utf-8").splitlines()
    if full:
        print("\n".join(text))
        return
    for l in text:
        s = l.strip()
        if s.startswith(("**", "## ", "- New:", "- NEW", "  - NEW", "# Later run")) or s.startswith("- ") and "|" in s and "closed" not in s:
            print(re.sub(r"\s*\|\s*https?://\S+", "", s.replace("**", ""))[:150])


def cmd_refresh(a):
    args = [sys.executable, str(HERE / "refresh.py")]
    if a.sheet:
        args += ["--role", sheet_name(a.sheet)]
    if a.preview:
        args.append("--dry-run")
    if a.new_only:
        args.append("--no-recheck")
    r = subprocess.run(args, cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    errs = [l for l in r.stdout.splitlines() if l.strip().startswith("!")]
    reps = sorted((HERE / CFG.get("reports_dir", "reports")).glob("*.md"), key=lambda p: p.stat().st_mtime)
    if reps:
        print("report:", reps[-1].stem)
        report_summary(reps[-1])
    for e in errs[:5]:
        print(e.strip())
    if r.returncode:
        print("refresh failed:", (r.stderr or r.stdout).strip().splitlines()[-1:])


def cmd_report(a):
    d = HERE / CFG.get("reports_dir", "reports")
    real = [p for p in sorted(d.glob("*.md"), key=lambda p: p.stat().st_mtime) if "preview" not in p.stem]
    p = d / f"{a.date}.md" if a.date else (real or [None])[-1]
    if not p or not p.exists():
        sys.exit("No report found.")
    print("report:", p.stem)
    report_summary(p, a.full)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="desk", description="AutoIntern. See the top of desk.py for examples.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status").set_defaults(f=cmd_status)
    p = sp.add_parser("next"); p.add_argument("-s", "--sheet"); p.add_argument("-n", type=int, default=8)
    p.add_argument("--sort", choices=["posted", "fit", "deadline"], default="fit")
    p.add_argument("--flagged", action="store_true", help="include mass-posted companies"); p.set_defaults(f=cmd_next)
    p = sp.add_parser("show"); p.add_argument("id"); p.set_defaults(f=cmd_show)
    p = sp.add_parser("brief"); p.add_argument("id"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_brief)
    p = sp.add_parser("mark"); p.add_argument("id"); p.add_argument("what"); p.add_argument("note", nargs="*")
    p.add_argument("--no-reach", action="store_true", help="don't look for a recruiter email"); p.set_defaults(f=cmd_mark)
    p = sp.add_parser("reach"); p.add_argument("id"); p.add_argument("what", nargs="?")
    p.add_argument("extra", nargs="*"); p.add_argument("--yes", action="store_true"); p.set_defaults(f=cmd_reach)
    p = sp.add_parser("mailout"); p.set_defaults(f=cmd_mailout)
    p = sp.add_parser("note"); p.add_argument("id"); p.add_argument("text", nargs="+"); p.set_defaults(f=cmd_note)
    p = sp.add_parser("add"); p.add_argument("url"); p.add_argument("company"); p.add_argument("role")
    p.add_argument("-s", "--sheet"); p.add_argument("--location"); p.add_argument("--stipend"); p.add_argument("--apply-by")
    p.add_argument("--note"); p.set_defaults(f=cmd_add)
    p = sp.add_parser("answers"); p.add_argument("key", nargs="?"); p.set_defaults(f=cmd_answers)
    p = sp.add_parser("resume"); p.add_argument("sheet"); p.set_defaults(f=cmd_resume)
    p = sp.add_parser("refresh"); p.add_argument("-s", "--sheet"); p.add_argument("--preview", action="store_true")
    p.add_argument("--new-only", action="store_true"); p.set_defaults(f=cmd_refresh)
    p = sp.add_parser("report"); p.add_argument("date", nargs="?"); p.add_argument("--full", action="store_true"); p.set_defaults(f=cmd_report)
    a = ap.parse_args()
    try:
        a.f(a)
    except (LookupError, ValueError, RuntimeError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
