# AutoIntern: every feature

AutoIntern finds paid internships, keeps them in one sheet per role, helps you apply one at a time, and follows up
with recruiters. It runs on Windows, in Python, with a browser dashboard and an optional Claude routine.
Checked end to end on 22 Dec 2026 (see the test log at the bottom).

## 1. Finding internships

| Source | How it works |
|---|---|
| Internshala | Category pages for each role, in each city you set, plus the work-from-home pages. Each new posting is opened to drop closed and PRO-only ones and flag any fee. |
| LinkedIn | Never crawled by a script. Postings come from Claude browsing LinkedIn in your own Chrome (one results page at a time, Bengaluru and India-remote, per role), from LinkedIn's job-alert emails (read-only from Gmail, if set up), or from "Add a listing". |
| Wellfound | Startup listings pages configured per role. |
| Hacker News | The monthly "Who is hiring?" thread and YC startups' job posts, kept only if open to India or worldwide remote. |
| Remote job boards | RemoteOK, Jobicy and Himalayas public feeds. Only internships open worldwide or to India, Asia or APAC are kept; US- or EU-only roles are dropped. |
| Company career portals | 23 companies' own job feeds (Greenhouse, Lever, Ashby; Workday sites are checked in Chrome): CloudSEK, Rubrik, Netskope, Databricks, MongoDB, Okta, Druva, HackerRank, Groww, Zscaler, Pure Storage, New Relic, InMobi, Elastic, Cloudflare, CRED, Meesho, Zeta, FamPay, Paytm, Mindtickle, Atlan, Sarvam AI. |
| Add a listing | Paste any posting (link, company, role, location, stipend, deadline); it's filed into the right sheet. Duplicates are refused. |

**Filtering and sorting, on every run**
- Each listing is filed into one role sheet by its title, in a fixed order, and never into two sheets.
- Keeps only listings at or above the minimum stipend, in your cities or remote, matching the role's title words.
  Sales, marketing, HR and similar titles are dropped unless a role asks for them.
- "Intern" is matched as a whole word, so "Internal Audit" and "International" roles stay out.
- Fit (High / Medium / Low) with a reason, from the skills in the posting against your resume skills.
- Fee mentions flagged ("do not pay"); PRO-only and closed postings skipped.
- Flagged companies: your caution list, plus companies that mass-post near-identical internships.
- Re-posts of roles you already applied to are reported but not added again.
- A real "Posted on" date, apply-by date, applicant count, duration and stipend range where the site gives them.

**Keeping the data current**
- Runs by itself every 3 hours from 9 AM (Windows Task Scheduler, no window, runs on battery, catches up after sleep).
- The first run each day re-checks every listing you haven't applied to; closed ones are removed (or kept as
  "Closed" if you prefer).
- A dated report after every run: new, closed, closing within 5 days, re-posts, per sheet.

## 2. The sheet

- `Internships.xlsx`: one tab per role plus a Summary tab. Columns for company, role, location, stipend, duration,
  posted, apply-by, applicants, fit and why, caution, source, applied, status, notes, link and resume link.
- Statuses: To apply, Applied, Interview, Offer, Rejected, Skipped, Closed.
- Every edit goes through one place that locks the file and merges changes made during a refresh. If Excel has the
  file open, it says so and catches up on the next run.

## 3. Applying

**With Claude (the "next-batch" skill)**
- Proposes a batch of 5-8, soonest deadline and High fit first, with fee and flag warnings; nothing opens until you OK it.
- Reads each posting through a short brief (open? fee? PRO? work, skills you have and lack, requirements, form questions)
  instead of whole pages, to keep token use low.
- Applies one at a time in your Chrome: uploads the role's resume through the file input, fills only your saved
  answers, unticks job-alert and follow boxes, shows you any written answer first, and submits only after your OK.
- Always asks you about stipend expectations, NDAs, relocation, office days, exclusivity, new self-ratings, age,
  address and any written answer. Never pays, never buys Internshala PRO, never types passwords or OTPs, never
  solves CAPTCHAs, never invents experience or numbers.
- Confirms on the site, then marks the row applied.
- "Search" means every source above in one sweep, with counts per source.

**By hand (the dashboard's Apply page)**
- The same queue, one listing at a time: key points, deadline, fit, the right resume, your saved answers with copy
  buttons, and a before-you-send checklist (still open, no fee, not PRO-only, location and dates, right resume,
  alerts unticked, confirm afterwards).

**Tailored resumes**
- One resume per role (Software Developer, Data Analyst, Cybersecurity) attached automatically by role.

## 4. Recruiter outreach

- After you mark a job applied, AutoIntern looks for a public hiring address: the posting first, then the company's own
  website (home page plus up to 4 careers, jobs, contact or about pages), obeying robots.txt. Free sources only.
- Ranks addresses: hiring mailboxes (careers@, hr@, jobs@) high; named people and general inboxes medium; support,
  sales, customer-service and similar addresses low (recorded, not drafted). Job boards, hiring systems and platform
  addresses are never used, and email addresses are never guessed.
- Writes a short note (about 120 words) linking the posting to two of your real wins, in your voice, with the role's
  resume attached, from your main Gmail account.
- Saves it to Gmail Drafts (or an .eml file if Gmail isn't set up). If you edit the draft in Gmail, your version is the one sent.
- Nothing goes out without your yes: you review and approve each email (dashboard button or Claude), and approved emails
  are sent together at 9:00 AM India time by a daily task. Sent mail lands in Gmail's Sent folder and is detected.
- One email per company (company names match across "Pvt Ltd" and spelling); no outreach for fee or flagged listings.
- No recruiter address? Asks one employee for a referral on LinkedIn instead: a connection note within LinkedIn's
  200-character limit (your college's alumni first), then a follow-up message with your resume once they accept, both after
  your OK, and logged so the company isn't contacted twice.

## 5. The dashboard (http://127.0.0.1:8765)

- **Listings:** a 10-second animated hero (search, cards, click, apply) on PC, live counts (to apply, closing this week,
  applied), sheet tabs with counts, filters (To apply, Applied, Skipped or closed, All), search, five sort orders,
  hide-flagged, one-click Applied / Skip, and a detail drawer with every field, the posting, the resume, status, notes
  and the recruiter-email line (find, review and approve, mark sent, referral).
- **Apply:** the by-hand queue (see section 3), filterable by sheet and order, including flagged companies if you choose.
- **Sources:** run a refresh now (all sheets or one, preview mode, skip the re-check, stop), every report by day,
  company boards (paste a careers link, detect its hiring system, test it, watch it), and schedule and filters
  (refresh frequency, minimum stipend, remove closed listings, flagged companies, LinkedIn status, open files).
- **Use Claude:** how a batch runs with Claude, with animated explanations.
- **Setup:** cities, work from home, minimum stipend, the recruiter-email switch, and roles with their Internshala
  categories, title words, skills and resume. Saving adds a sheet tab for a new role; removing a role never deletes data.
- **Add a listing:** a form for postings found anywhere.
- Runs in the background from login and restarts itself if it stops; answers only your own computer.
- Desktop shortcut with the AutoIntern cat icon.

## 6. Commands (`python desk.py ...`)

`status`, `next` (by sheet, count, sort, flagged), `show`, `brief`, `mark` (applied, skipped, interview, offer,
rejected, closed, todo; `--no-reach`), `note`, `add`, `answers`, `resume`, `refresh` (preview, new-only, one sheet),
`report`, `reach` (find now, show, approve, send, sent, note, referral, status) and `mailout`. Also `ats.py detect` /
`ats.py test`, `remote_boards.py`, `hn.py` and `linkedin_mail.py` to check a single source.

## 7. Running by itself

| Task | When |
|---|---|
| Internship Refresh | Every 3 hours from 9 AM |
| AutoIntern Mail | 9:00 AM India time daily (approved emails only) |
| AutoIntern Dashboard | At login, kept running |

Logs: `logs/refresh.log`, `logs/mail.log`, `logs/dashboard.log`. One installer (`install_task.ps1`) sets up all three.

## 8. Privacy and safety

- Your answers, config, Gmail login, outreach log and drafts stay on this computer (git-ignored).
- Every web request checks robots.txt, pauses between pages and identifies as a normal browser.
- LinkedIn is never scraped by a script; Workday sites aren't hammered.
- The Gmail app password only reads alert emails, saves drafts and sends emails you approved.

## 9. Extras

- Promo and launch videos built in code (`promo/`, `launch/`), rendered to MP4 with `render.py`.
- Open source on GitHub (jitvanChadha/AutoIntern), with a first-run Setup page so anyone can use it for their own roles.
- 81 automated tests.

## Test log, 22 Dec 2026

- 80 automated tests pass; every Python and JavaScript file compiles.
- Every `desk.py` command run on the real data (read-only ones) or on a throwaway copy (add, note, mark, the full
  recruiter chain with sending disabled); all worked.
- Every source fetched on its own: remote boards (CertiK), Hacker News (December thread), Rubrik's portal (2 internships),
  portal detection (FamPay on Lever).
- Full refresh with re-check: 59 open listings checked, none closed since the morning run (which had closed 4 and added 1).
- Dashboard: every page, filter, sort, search, the drawer, the recruiter line, Apply, Sources sub-pages, Use Claude,
  Setup and Add a listing checked in the browser; no console errors.
- All three scheduled tasks healthy.
- Fixed during the test: customer-service addresses (like services@) are now low confidence, so they aren't drafted;
  the page text now lists LinkedIn and the remote boards as sources.
