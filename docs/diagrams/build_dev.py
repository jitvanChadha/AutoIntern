"""Developer edition of the AutoIntern slides: modules, functions, files, protocols. Same frame as build.py.
python build_dev.py [scale]   -> dev-slide-1.html .. -5.html and autointern-dev-slide-1.png .. -5.png
"""
import sys

import build as B
from build import ACCENT, CARD, CARD2, INK, MUTED, PAPER, RULE, SOFT, arrow, esc, icon

B.N = 5


def node(x, y, w, h, name, lines=(), ic=None, accent=False, mono=True, size=21):
    """A node whose name is a file or function (Geist Mono) or a plain name (Inter), with mono detail lines."""
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{"#1E1510" if accent else CARD}" '
           f'stroke="{ACCENT if accent else RULE}" stroke-width="{2 if accent else 1.5}"/>']
    tx = x + 20
    if ic:
        out.append(icon(ic, x + 16, y + 16, color=ACCENT if accent else INK))
        tx = x + 82
    fam, wt = ("Geist Mono", 500) if mono else ("Inter", 600)
    out.append(f'<text x="{tx}" y="{y + 38}" font-family="{fam}" font-weight="{wt}" font-size="{size}" fill="{ACCENT if accent and mono else INK}">{esc(name)}</text>')
    first, lh = (64, 22) if h >= 100 else (60, 20)
    for i, l in enumerate(lines):
        out.append(f'<text x="{tx}" y="{y + first + i * lh}" font-family="Geist Mono" font-weight="500" font-size="14.5" fill="{MUTED}">{esc(l)}</text>')
    return "".join(out)


def chip(x, y, t, w=None):
    w = w or len(t) * 8.9 + 26
    return (f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="6" fill="{CARD2}" stroke="{RULE}"/>'
            f'<text x="{x + w / 2}" y="{y + 22}" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14.5" fill="{INK}">{esc(t)}</text>'), w


def label(x, y, t, accent=False):
    w = len(t) * 9.6 + 16
    return (f'<rect x="{x - w / 2}" y="{y - 13}" width="{w}" height="26" rx="3" fill="{PAPER}"/>'
            f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" '
            f'letter-spacing=".06em" fill="{ACCENT if accent else MUTED}">{esc(t)}</text>')


def page(n, *a, **kw):
    return B.slide(n, *a, **kw).replace(f"AutoIntern, slide {n} of", f"AutoIntern for developers, slide {n} of")


# =============== 1. architecture
def d1():
    d = []
    # arrows first
    d.append(arrow([(290, 712), (290, 740)]))                                   # sources -> refresh
    d.append(arrow([(290, 840), (290, 876)], accent=True))                      # refresh -> sheet_ops
    d.append(arrow([(500, 926), (580, 926)], accent=True, label="LOCKED", lx=540, ly=900))
    d.append(arrow([(220, 1028), (220, 976)]))                                  # desk -> sheet_ops
    d.append(arrow([(540, 1028), (540, 1002), (440, 1002), (440, 976)]))        # server -> sheet_ops
    d.append(arrow([(860, 1128), (860, 1156), (300, 1156), (300, 1128)], label="RUNS DESK.PY", lx=580, ly=1156))
    d.append(arrow([(150, 1128), (150, 1180)]))                                 # desk mark -> recruiter
    d.append(arrow([(500, 1222), (580, 1222)], label="MAIL", lx=540, ly=1196))
    # sources container
    d.append(f'<rect x="80" y="590" width="920" height="122" rx="10" fill="{CARD}" stroke="{RULE}" stroke-width="1.5"/>')
    d.append(f'<text x="100" y="620" font-family="Inter" font-weight="600" font-size="19" fill="{INK}">Sources</text>'
             f'<text x="186" y="620" font-family="Geist Mono" font-weight="500" font-size="14" fill="{MUTED}">all reads go through common.fetch() or a JSON API</text>')
    rows = [["HTML  Internshala, Wellfound", "JSON  Greenhouse, Lever, Ashby"],
            ["JSON  RemoteOK, Jobicy, Himalayas", "Algolia  HN", "IMAP  LinkedIn"]]
    for r, ts in enumerate(rows):
        x = 100
        for t in ts:
            c, w = chip(x, 634 + r * 38, t)
            d.append(c); x += w + 10
    d.append(node(80, 740, 420, 100, "refresh.py", ["ats.py, remote_boards.py, hn.py,", "linkedin_mail.py  (every 3 h)"], "repeat"))
    d.append(node(80, 876, 420, 100, "sheet_ops.py", ["the only code that writes the sheet", "lock, ids, merge-on-refresh"], "lock", accent=True))
    d.append(node(580, 876, 420, 100, "Internships.xlsx", ["one tab per role + Summary", "openpyxl, git-ignored"], "sheet"))
    d.append(node(80, 1028, 280, 100, "desk.py", ["13-command CLI", "short output"], "dash", size=20))
    d.append(node(400, 1028, 280, 100, "server.py", ["127.0.0.1:8765", "+ ui/ vanilla JS"], "browser", size=20))
    d.append(node(720, 1028, 280, 100, "SKILL.md", ["next-batch routine", "Claude + Chrome"], "spark", size=20))
    d.append(node(80, 1180, 420, 84, "recruiter.py", ["find, draft, approve, send"], "search", size=20))
    d.append(node(580, 1180, 420, 84, "Gmail", ["Drafts + Sent, app password"], "mail", mono=False, size=20))
    body = ["<b>Stack:</b> Python 3.11 standard library plus <span class='o'>openpyxl</span>, a vanilla-JS dashboard with no framework, "
            "pytest, and Windows Task Scheduler. Claude drives it through a Claude Code skill and Claude in Chrome.",
            "<b>Rule of the codebase:</b> one module per job, and only <b>sheet_ops.py</b> touches the spreadsheet."]
    return page(1, "How <em>AutoIntern</em> is built", "Architecture for developers", body, "".join(d),
                "One writer, three front ends.", "Ingest feeds the sheet; the CLI, dashboard and Claude all read and mark it.",
                "Sources feed refresh.py into sheet_ops.py and Internships.xlsx; desk.py, server.py and the Claude skill sit on top; recruiter.py talks to Gmail.",
                body_h=170, h1=84, dy=0)


# =============== 2. ingest pipeline
def d2():
    d = []
    mods = [("common.py", "Internshala, Wellfound HTML"), ("ats.py", "Greenhouse, Lever, Ashby JSON"),
            ("remote_boards.py", "RemoteOK, Jobicy, Himalayas"), ("hn.py", "HN via Algolia API"),
            ("linkedin_mail.py", "LinkedIn alerts over IMAP")]
    top, mh, gap = 600, 76, 14
    fx, fy, fw, fh = 600, 640, 410, 96            # refresh.find_new()
    for k in range(5):
        cy = top + k * (mh + gap) + mh / 2
        ty = fy + fh * (k + 1) / 6
        vx = 512 + 12 * k
        d.append(arrow([(470, cy), (vx, cy), (vx, ty), (fx, ty)]))
    d.append(arrow([(805, fy + fh), (805, 790)]))
    d.append(arrow([(805, 990), (805, 1052)], accent=True))
    d.append(arrow([(470, 1110), (600, 1110)], dashed=True, label="DAILY", lx=535, ly=1084))
    for k, (m, s) in enumerate(mods):
        d.append(node(70, top + k * (mh + gap), 400, mh, m, [s], size=19))
    d.append(node(fx, fy, fw, fh, "refresh.find_new()", ["fetch() -> fetch_page.py:", "robots.txt, 2-5 s random delay"], size=19))
    d.append(node(fx, 790, fw, 200, "filters (common.py)", ["classify()     one sheet by title", "location_ok()  city or remote",
                                                            "min stipend    from config.json", "is_caution()   fees, mass posting",
                                                            r"\bintern(s|ship)?\b  whole word", "fit_for()      skills vs resume"], size=19))
    d.append(node(fx, 1052, fw, 116, "sheet_ops.add_listing()", ["dedupe by canonical_url()", "+ reports/YYYY-MM-DD.md"], accent=True, size=19))
    d.append(node(70, 1060, 400, 100, "refresh.still_open()", ["re-checks unapplied rows,", "first run of each day"], size=19))
    body = ["<b>Every source is its own module</b> returning plain dicts, so adding a site means one parser and one line in refresh.py.",
            "<b>Politeness is central:</b> every HTML page goes through <b>common.fetch()</b>, which shells out to ai-job-search's fetch_page.py for robots.txt and size limits. LinkedIn is never crawled."]
    return page(2, "The <em>ingest</em> pipeline", "From five parsers to one sheet", body, "".join(d),
                "Five parsers, one filter chain.", "Every listing passes each check before it reaches the sheet.", "Five source modules feed refresh.find_new(), then a chain of filters, then sheet_ops.add_listing(); still_open() re-checks daily.",
                foot="First 12 days: <b>35 scheduled runs</b>, <b>73 listings added</b>, <b>48 expired removed</b>", body_h=196, h1=90, dy=34)


# =============== 3. data layer
def d3():
    d = []
    d.append(arrow([(370, 770), (440, 770)]))
    d.append(arrow([(720, 770), (790, 770)], accent=True, label="SAVE", lx=755, ly=744))
    d.append(node(70, 700, 300, 140, "Three writers", ["refresh.py", "desk.py mark/add/note", "server.py /api/mark"], "user", mono=False, size=20))
    d.append(node(440, 690, 280, 160, "sheet_lock()", ["os.O_CREAT | O_EXCL", "stale after 120 s", "waits 30 s, then", "raises SheetBusy"], "lock", size=20))
    d.append(node(790, 710, 220, 120, "Internships.xlsx", ["tab per role", "+ Summary"], None, accent=True, size=18))
    for i, (n, ls) in enumerate([("row_id()", ["sha1(link)[:6]", "the ids in desk.py"]),
                                 ("canonical_url()", ["one row per posting,", "tracking params dropped"]),
                                 ("merge_user_edits()", ["keeps marks made", "during a refresh"])]):
        d.append(node(70 + i * 320, 900, 300, 116, n, ls, size=19))
    d.append(f'<rect x="70" y="1060" width="940" height="200" rx="10" fill="{CARD}" stroke="{RULE}" stroke-width="1.5" stroke-dasharray="5,4"/>')
    d.append(icon("lock", 90, 1080))
    d.append(f'<text x="156" y="1110" font-family="Inter" font-weight="600" font-size="21" fill="{INK}">Private, git-ignored</text>'
             f'<text x="156" y="1136" font-family="Geist Mono" font-weight="500" font-size="14.5" fill="{MUTED}">templates committed as *.example.*</text>')
    files = [("config.json", "roles, boards, stipend"), ("answers.json", "form answers, wins"), ("secrets.env", "Gmail app password"),
             ("recruiter.json", "outreach log"), ("outbox/", ".eml fallback drafts"), ("reports/, logs/", "per-run output")]
    for i, (f, s) in enumerate(files):
        x, y = 90 + (i % 3) * 306, 1172 + (i // 3) * 44
        d.append(f'<text x="{x}" y="{y}" font-family="Geist Mono" font-weight="500" font-size="15.5" fill="{INK}">{f}</text>'
                 f'<text x="{x}" y="{y + 19}" font-family="Geist Mono" font-weight="500" font-size="13" fill="{SOFT}">{s}</text>')
    body = ["<b>A spreadsheet as the database</b>, because the user lives in Excel. That makes concurrency the hard part: "
            "a 3-hour refresh, the CLI and the dashboard can all write at once.",
            "<b>The fix:</b> one module owns every write, takes an exclusive lock file, and re-reads the sheet before saving so nothing a person marked is lost."]
    return page(3, "The <em>data</em> layer", "Safe writes to a spreadsheet", body, "".join(d),
                "One writer, one lock.", "A lock file and a re-read before every save keep concurrent writes safe.", "Three writers go through sheet_lock() into Internships.xlsx; row ids, canonical URLs and merge-on-refresh keep it consistent; private files stay git-ignored.",
                body_h=196, dy=-30)


# =============== 4. front ends
def d4():
    d = []
    cols = [(70, "desk.py", "dash", ["13 commands:", "status next brief", "mark reach add", "answers report ...", "", "fixed short output,", "so Claude spends", "few tokens per call"]),
            (390, "server.py", "browser", ["ThreadingHTTPServer", "127.0.0.1:8765 only", "28 JSON routes", "", "guard: exact Host,", "Origin, Content-Type", "X-Frame-Options DENY", "ui/: esc() all text"]),
            (710, "SKILL.md", "spark", ["Claude Code skill", "\"next batch\"", "", "drives desk.py,", "never the sheet", "Claude in Chrome", "fills the forms", "stops for your OK"])]
    for x, n, ic, ls in cols:
        d.append(arrow([(x + 150, 1004), (x + 150, 1060)], accent=(n == "SKILL.md")))
    for x, n, ic, ls in cols:
        d.append(node(x, 640, 300, 364, n, ls, ic, accent=(n == "SKILL.md"), size=21))
    d.append(node(70, 1060, 940, 110, "Shared core", ["sheet_ops.py   brief.py   recruiter.py   setup_cfg.py   common.py"], "lock", mono=False, size=21))
    d.append(f'<text x="540" y="1214" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="15" fill="{MUTED}">'
             f'Out of tokens? The dashboard runs the same queue by hand.</text>')
    body = ["<b>Three ways in, one core.</b> The CLI exists so Claude can work for very few tokens: it reads a 5-line brief instead of a whole job page.",
            "<b>The dashboard</b> is stdlib-only and answers just this machine, with a guard that blocks other websites and DNS rebinding."]
    return page(4, "Three <em>front ends</em>", "CLI, dashboard and Claude on one core", body, "".join(d),
                "Three ways in, one core.", "Each front end calls the same modules; none edits the sheet itself.", "desk.py, server.py and the Claude skill sit side by side on a shared core of sheet_ops, brief, recruiter, setup_cfg and common.",
                body_h=170, h1=90, dy=-10)


# =============== 5. outreach, scheduling, tests
def d5():
    d = []
    steps = [("recruiter.find()", ["posting, then company site", "robots.txt, never guessed"]),
             ("draft()", ["2 wins from answers.json", "+ role resume attached"]),
             ("save_draft()", ["IMAP APPEND [Gmail]/Drafts", "imap.gmail.com:993"]),
             ("approve()", ["user confirms To + body", "status -> approved"]),
             ("send_approved()", ["SMTP_SSL smtp.gmail.com:465", "draft removed, log updated"])]
    for k in range(4):
        d.append(arrow([(285, 590 + k * 110 + 92), (285, 590 + (k + 1) * 110)], accent=(k == 2)))
    d.append(arrow([(580, 1076), (500, 1076)], label="9 AM", lx=540, ly=1050))
    for k, (n, ls) in enumerate(steps):
        d.append(node(70, 590 + k * 110, 430, 92, n, ls, accent=(k == 3), size=19))
    tasks = [(590, "Internship Refresh", ["every 3 h from 09:00", "scheduled_run.pyw"], "repeat"),
             (760, "AutoIntern Dashboard", ["at logon, restarts", "dashboard_service.pyw"], "browser"),
             (1030, "AutoIntern Mail", ["daily 09:00 IST", "scheduled_mail.pyw"], "clock")]
    for y, n, ls, ic in tasks:
        d.append(node(580, y, 430, 92, n, ls, ic, mono=False, size=20))
    d.append(f'<text x="795" y="912" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" fill="{SOFT}">registered by install_task.ps1</text>'
             f'<text x="795" y="934" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" fill="{SOFT}">no window, runs on battery,</text>'
             f'<text x="795" y="956" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" fill="{SOFT}">catches up after sleep</text>')
    d.append(f'<rect x="70" y="1150" width="940" height="84" rx="10" fill="{CARD}" stroke="{RULE}" stroke-width="1.5"/>')
    d.append(icon("check", 90, 1168))
    d.append(f'<text x="156" y="1186" font-family="Inter" font-weight="600" font-size="21" fill="{INK}">81 pytest tests in 8 files</text>'
             f'<text x="156" y="1212" font-family="Geist Mono" font-weight="500" font-size="14.5" fill="{MUTED}">IMAP, SMTP and fetch are faked: the suite never touches the network</text>')
    body = ["<b>Outreach is a small state machine</b> stored in recruiter.json: none, found, drafted, approved, sent, or referral asked, with one entry per company.",
            "<b>Nothing sends itself:</b> only approve() moves a draft to approved, and the 9 AM task sends only approved ones, so a scraped page can never trigger mail."]
    return page(5, "Outreach and <em>scheduling</em>", "IMAP, SMTP and three Windows tasks", body, "".join(d),
                "Draft by day, send at 9.", "Only approve() can queue an email; Task Scheduler does the rest.", "recruiter.find, draft, save_draft, approve and send_approved, beside the three Task Scheduler tasks, with the 81-test suite below.",
                foot="github.com/jitvanChadha/AutoIntern", body_h=196, h1=80, dy=26)


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    pages = [d1(), d2(), d3(), d4(), d5()]
    for i, h in enumerate(pages, 1):
        (B.HERE / f"dev-slide-{i}.html").write_text(h, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": B.W, "height": B.H}, device_scale_factor=float(sys.argv[1]) if len(sys.argv) > 1 else 2)
        for i in range(1, 6):
            pg.goto((B.HERE / f"dev-slide-{i}.html").as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
            pg.screenshot(path=str(B.HERE / f"autointern-dev-slide-{i}.png"))
        b.close()
    print("wrote 5 dev slides")
