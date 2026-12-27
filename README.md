# AutoIntern

**AutoIntern finds internship listings while you sleep and keeps every application in one spreadsheet.**

AutoIntern searches Internshala, Wellfound, Hacker News, remote job boards and company career boards (Greenhouse, Lever, Ashby) every
three hours, files each paid internship into a sheet per role (the example sets up Software Developer, Data Analyst and
Cybersecurity; pick your own on the Setup page),
and gives you a local dashboard and a Claude Code routine for applying, one listing at a time, with the right resume.
**Nothing here ever submits an application on its own.**

![The Listings page of the dashboard](launch/assets/listings.png)

I built it for my own internship search and used it to send 60 applications in December 2026.

## Results from my own use

Numbers from the author's own sheet, scheduler log and outreach log for the first 12 days (to 27 Dec 2026):

- **30 sources**: Internshala, LinkedIn, Wellfound, Hacker News, three remote job boards and 23 company career portals
  (Greenhouse, Lever, Ashby; listed in `config.example.json`).
- **238 listings** tracked across three role sheets, found by the scheduled search and by browsing; **26 flagged** for mass
  posting.
- **35 scheduled refresh runs** added **73 new listings** and removed **48 expired ones**.
- **97 applications** submitted (each approved by hand), **25 listings skipped**, **10 outreach emails** sent after review.
- **82 automated tests**.

## How it's built

Five slides for developers: the architecture, the ingest pipeline, the data layer, the three front ends, and outreach
with scheduling and tests. Every module, function, host and port on them is taken from this repository.

<p>
<img src="docs/diagrams/autointern-dev-slide-1.png" width="49%" alt="Architecture: sources feed refresh.py into sheet_ops.py, the only writer to Internships.xlsx; desk.py, server.py and the Claude skill sit on top; recruiter.py talks to Gmail">
<img src="docs/diagrams/autointern-dev-slide-2.png" width="49%" alt="Ingest pipeline: five parser modules feed refresh.find_new(), then a chain of filters, then sheet_ops.add_listing()">
</p>
<p>
<img src="docs/diagrams/autointern-dev-slide-3.png" width="49%" alt="Data layer: three writers go through sheet_lock() into Internships.xlsx, with row ids, canonical URLs and merge-on-refresh; private files stay git-ignored">
<img src="docs/diagrams/autointern-dev-slide-4.png" width="49%" alt="Three front ends: desk.py, server.py and the Claude skill on one shared core">
</p>
<p>
<img src="docs/diagrams/autointern-dev-slide-5.png" width="49%" alt="Outreach and scheduling: find, draft, save_draft over IMAP, approve, send_approved over SMTP, three Task Scheduler tasks, 81 tests">
</p>

The slides are built in code: `python docs/diagrams/build_dev.py` renders them with your installed Chrome (needs
`pip install playwright`).

## Quick start

Requirements: Windows 10 or 11 (the scheduler and launcher use Task Scheduler and a `.bat` file), Python 3.11 or newer
on your PATH, and curl (built into Windows).

```powershell
git clone https://github.com/jitvanChadha/AutoIntern.git
git clone https://github.com/ai-job-search-dev/ai-job-search.git   # the polite page fetcher, cloned next to AutoIntern
cd AutoIntern
pip install -r requirements.txt
python desk.py status
```

The first run copies `config.example.json` to `config.json` and `answers.example.json` to `answers.json`, and creates
an empty `Internships.xlsx`. Then:

1. Double-click **`Open AutoIntern.bat`** (or run `python server.py`). The dashboard opens on **Setup** the first
   time: pick your cities, work from home, minimum stipend and your roles (from a list of common fields or your own),
   upload a resume for each role, and press **Save setup**. Each role gets its own sheet.
2. Fill in your own answers in `answers.json`.
3. Press **Find new listings**, or run `python refresh.py`, to search now.

Your `config.json`, `answers.json`, `secrets.env`, spreadsheet, resumes, reports and logs are git-ignored, so they
never leave your computer.

## Two ways to use it

| | With Claude | By yourself (manual mode) |
|---|---|---|
| Start | Open Claude Code in this folder and say "next batch" (skill: `next-batch`) | Double-click `Open AutoIntern.bat`, then **Apply** |
| What's left | `python desk.py next` | Apply tab queue, or Listings |
| Posting essentials | `python desk.py brief <id>` | "Show key points" |
| Form answers | `python desk.py answers` | "Your saved answers" with Copy buttons |
| Record it | `python desk.py mark <id> applied` | "I applied" / "Skip it" |

Both use the same sheet, the same answers (`answers.json`) and the same checklist, so you can switch at any point,
for example when Claude's usage runs out mid-batch.

`desk.py` exists to save tokens. Every command prints a few short lines, so Claude doesn't need to open the sheet,
read whole job pages or take screenshots to know what to do. Run `python desk.py -h` for the list.

## What's in here

| File | What it does |
|---|---|
| `refresh.py` | Finds new paid internships, re-checks the ones you haven't applied to, updates the sheet, writes a report |
| `desk.py` | The command tool (status, next, brief, mark, reach, add, answers, refresh, report) |
| `recruiter.py` | Recruiter email: finds a public company address and saves a draft for you to send (see below) |
| `sheet_ops.py` | The only code that edits the sheet: locking, short ids, keeping your edits during a refresh |
| `brief.py` | Reads a posting's essentials (Internshala, Greenhouse, Hacker News) |
| `answers.json` | Your saved form answers, the things to always decide yourself, and the checklist (template: `answers.example.json`) |
| `mark.py` | Old name; forwards to desk.py |
| `common.py` | Shared code: polite fetching, site parsers, safe sheet editing |
| `server.py`, `ui/` | The dashboard (`Open AutoIntern.bat` starts it) |
| `linkedin_mail.py` | LinkedIn postings from LinkedIn's job alert emails (reads alerts only) |
| `hn.py` | Internships from Hacker News (Who is hiring? thread, YC job posts) |
| `remote_boards.py` | Remote internships from RemoteOK, Jobicy and Himalayas, open to India / Asia / anyone |
| `scheduled_mail.pyw` | The 9:00 AM run that sends the recruiter emails you approved |
| `dashboard_service.pyw` | Keeps the dashboard running in the background and restarts it if it stops |
| `ats.py` | Reads company career boards (Greenhouse, Lever, Ashby, Workday) and detects which one a careers page uses |
| `config.json` | Your settings: roles, search pages, minimum stipend, locations, resumes, flagged companies (template: `config.example.json`) |
| `.claude/skills/next-batch/SKILL.md` | Claude's routine (copy the folder to `~/.claude/skills/` to use it from any folder) |
| `scheduled_run.pyw` / `install_task.ps1` | Run it every 3 hours from 9 AM through Windows Task Scheduler, with no window |
| `reports/` | One report per day: new listings, closed ones, deadlines in the next 5 days |
| `logs/refresh.log` | Output of the scheduled runs |
| `token-analysis.md` | Why `desk.py` exists: how many tokens each way of applying costs Claude |
| `promo/`, `launch/` | The two promo videos, built in HTML, CSS and JS (see below) |

## The dashboard

Double-click **`Open AutoIntern.bat`**. Your browser opens http://127.0.0.1:8765 and stays connected to the
same sheet, reports and settings as everything else. The dashboard runs in the background (`dashboard_service.pyw`,
started at login once you've run `install_task.ps1`, and restarted if it stops), so closing the tab doesn't stop it.
Its output goes to `logs\dashboard.log`.

- **Listings**: your sheets with what's left, newest posting first (or best fit, closing soonest, stipend). Open a posting, then mark it
  Applied or Skip. Click a row for details, the right resume, status (Interview, Offer, Rejected...) and notes.
- **Refresh**: run the search now, for one sheet or all of them, or as a preview that doesn't touch the sheet.
- **Reports**: every refresh's report by day.
- **Company boards**: paste a careers link, detect its hiring system, test it, and start watching it.
- **Settings**: minimum stipend, flagged companies, and how often the refresh runs (or turn it off).
- **Setup**: where to look and which roles to search for (see "Changing what it looks for").

It only answers your own browser on this computer. If `Internships.xlsx` is open in Excel, changes can't be saved:
close Excel and click again.

## A. Automatic refresh (every 3 hours)

What each run does:
1. Searches Internshala category pages, Wellfound, the company career boards under `company_boards`, and Hacker News
   (the monthly "Who is hiring?" thread and YC startups' job posts, kept only if open to India or worldwide remote),
   and the remote job boards RemoteOK, Jobicy and Himalayas (internships open worldwide or to India, Asia or APAC only;
   turn off with `"remote_boards": false`).
   Every new listing is filed under one of your roles by its title (`title_rule` in `config.json`, in the order of
   `classify_order`), whichever search found it, and never goes into two sheets.
2. Keeps only listings that pay at least your minimum stipend, are in one of your cities or remote, and match the
   role's title words. Sales, marketing, HR and similar titles are dropped, unless one of your roles asks for them.
3. Opens each new Internshala posting: drops closed and PRO-only ones, flags any mention of a fee.
4. Re-checks every row you haven't applied to (first run of the day only, to keep the number of page loads low). Closed rows are removed (set `remove_closed_unapplied` to `false`
   in `config.json` to keep them marked "Closed" instead).
5. Re-posts of a role you already applied to are listed in the report but not added again.
6. Adds new rows with fit, caution flag, resume link and a real **Posted on** date, then writes
   `reports/YYYY-MM-DD.md` (later runs the same day are added below the first).

Pages are fetched through ai-job-search's `fetch_page.py`, which obeys each site's robots.txt, with a few seconds'
pause between pages.

**LinkedIn** blocks automated tools from its job pages (robots.txt), so it is never crawled. Its postings come in two ways:
- **Job alert emails** (`linkedin_mail.py`): set alerts on LinkedIn, then put your Gmail address and a Google app
  password in `secrets.env` (copy `secrets.example.env`). Each refresh reads the last 3 days of alert emails,
  read-only, and adds the internships. Settings in the dashboard shows the steps and whether it's connected.
- **Add a listing** in the dashboard: paste the link, company and role; it is filed into the right sheet.
Indeed isn't covered automatically either; check it during a "next batch" session.

Run it by hand:
```powershell
python refresh.py --dry-run                 # see what it would change
python refresh.py                           # update the sheet
python refresh.py --role "Cybersecurity"    # one sheet only
```
If `Internships.xlsx` is open in Excel the sheet can't be saved; the report says so and the next run catches up.

Schedule it (once):
```powershell
powershell -ExecutionPolicy Bypass -File install_task.ps1
```
It runs every 3 hours from 09:00, on battery too. Change it with `-Time 08:00 -EveryHours 6` (24 = once a day), remove it with
`-Remove`, or do the same from the dashboard's Settings. The task runs while you are logged in to Windows. The same
script also sets up the dashboard to start at login.

## B. Applying with Claude ("next batch")

You need a Claude Pro plan or higher, Claude Code and the Claude in Chrome extension (applications happen in your own
Chrome, where your logins are). Open Claude Code in this folder and say **"next batch"** (or "next batch, cybersecurity").
Claude then:
- lists what's left (`python desk.py next`), reads each posting's brief, proposes 5-8, and flags anything risky;
- applies one at a time in your Chrome, with the right resume;
- fills only answers you have already given (`answers.json`), shows you any written answer before sending,
  and stops for anything only you can decide (expected CTC, NDAs, relocation, new accounts, OTPs);
- marks each one in the sheet once the site confirms it.

Edit `answers.json` whenever an answer changes; Claude and the dashboard both read it.

### Recruiter email

When you mark a job applied (from `desk.py`, the dashboard or Claude), AutoIntern looks for a public email address at
that company and, if it finds one, writes a short note for you to send.

- **Where it looks, free sources only:** the posting itself (Internshala, Hacker News and pages you added often print
  an address), then the company's own website: its home page and its careers, jobs, contact and about pages, five
  pages at most, obeying robots.txt. It never guesses addresses, never uses paid finder services, never touches
  LinkedIn, and skips job-board, no-reply, support and sales mailboxes.
- **What it writes:** about 120 words that link two things from the posting to two real things you did, taken only
  from the `wins` list in `answers.json` (put your strongest first). The resume for that role is attached.
- **Nothing goes out without your yes, and mail goes out at 9:00 AM.** With `secrets.env` set up, the note is saved in
  your Gmail **Drafts**. Approve it with the dashboard's **Review and approve** button (it shows the exact email first)
  or `python desk.py reach <id> approve` after reading `reach <id> send`. Every approved email is sent at 9:00 AM India
  time by the "AutoIntern Mail" task (`install_task.ps1 -MailAt 09:00 -MailZone "India Standard Time"`; it runs
  `desk.py mailout`, log in `logs\mail.log`). You can still send any draft yourself from Gmail. Without `secrets.env`, the note is saved as
  `outbox/<id>.eml`, which opens in your mail app.
- **No recruiter address?** Ask one employee for a referral on LinkedIn instead: `python desk.py reach <id> note <FirstName>`
  writes the connection note (200 characters, LinkedIn's limit) and the follow-up message to send with your resume once
  they accept; `reach <id> referral "<Full Name>" <profile url>` records who you asked. AutoIntern never guesses
  email addresses.
- **Rules:** one email per company, nothing for listings with a fee or caution flag, and low-confidence addresses
  (support@, sales@) are recorded but not drafted.
- **Commands:** `python desk.py reach <id>` (now), `reach <id> send [--yes]`, `python desk.py reach status` (all of them;
  also notices which drafts you've sent), `python desk.py reach <id> sent`, and `mark ... --no-reach` to skip it once.
- **Turn it off:** untick it on the Setup page, or set `"recruiter_email": {"auto_on_apply": false}` in `config.json`.

Safe to edit while a refresh runs: a refresh takes a few minutes, and when it saves it keeps anything you marked or
added in the meantime.

## Changing what it looks for

Use the **Setup** tab for the everyday changes: cities, work from home, minimum stipend, and roles with their
Internshala categories, title words, skills and resume. Saving adds a sheet tab for any new role. Removing a role
stops the search for it but never deletes its tab or rows. Internshala searches are built from each category and
city (`marketing-internship-in-pune`, plus `work-from-home-marketing-internships`), so it covers India only for now.
`desk.py` shortcuts come from the role names: `swe`, `da` and `cyb` for the example roles, and the initials or the
first word for your own (`pd` or `product` for Product Design).

Everything else is in `config.json`: Wellfound pages under a role, a role's `exclude` pattern, `caution_companies`.

To follow a company's own careers page:
```powershell
python ats.py detect https://company.com/careers      # tells you the ats and board id
python ats.py test greenhouse cloudsek                # shows the internships it would find
```
Then add `{"company": "...", "ats": "...", "board": "...", "roles": {"Cybersecurity": "secur|threat"}}` to
`company_boards`. Greenhouse, Lever and Ashby work. Workday sites usually refuse scripted requests (Speedcast did),
so check those during a "next batch" session instead.

The company-board idea comes from reverse-api-engineer (github.com/kalil0321/reverse-api-engineer): career pages
load their jobs from an applicant-tracking system's public feed, which is cleaner to read than the page itself.

## Promo videos

`promo/` (a 17-second motion piece) and `launch/` (a launch video, 15 seconds by default, 42 with `?long`) are plain
HTML, CSS and JS with a deterministic timeline. Open their `index.html` to preview with a scrubber, or render an MP4
with your installed Chrome (needs `pip install playwright pillow`, no ffmpeg):

```powershell
cd launch
python render.py video              # 1080x1350, 15 s
python render.py video --f 169      # 1920x1080
python render.py video --long       # the 42-second cut
```

`launch/capture.py` re-takes the dashboard screenshots the launch video uses (the dashboard must be running).

## Author

Built by **Jitvan Chadha**: [GitHub](https://github.com/jitvanChadha), [LinkedIn](https://www.linkedin.com/in/jitvan07),
[portfolio](https://portfoliobyjitvan.vercel.app).

Page fetching uses `fetch_page.py` from [ai-job-search](https://github.com/ai-job-search-dev/ai-job-search) (MIT).

## License

MIT, see [LICENSE](LICENSE).
