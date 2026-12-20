---
name: next-batch
description: The user's internship applications. Use for "next batch", "apply to more internships", "keep applying", "what's left to apply to", "internship status", "check new internships", or any request about Internships.xlsx, the internship dashboard or the automation folder. Drives the desk.py tool so applying costs few tokens.
---

# AutoIntern

Everything lives in this repository's root folder (the one holding `desk.py`). Run every command from there:
`python desk.py ...`.
The sheet is the `sheet` path in `config.json` (default `Internships.xlsx`). Never open or parse it yourself: desk.py does.

## Token rules (the point of this tool)
- Get facts from desk.py, not from files or pages. Its output is a few short lines on purpose.
- `desk.py brief <id>` instead of reading a posting page. It says whether the posting is open and whether it
  mentions a fee or needs PRO, and lists the work, the skills asked versus the user's, the requirements and the
  form's questions. Skip closed, fee or PRO-only postings straight from the brief, without opening the browser.
- In the browser: navigate straight to the posting link. Use `find` and `form_input` with refs and batch the steps
  with `browser_batch`. No full `read_page` trees, no `get_page_text` on job pages (the brief already covers them).
  Take a screenshot only to check the final form before submitting, at scale 0.5 or lower.
- Don't re-read this skill, the README or config.json during a batch. Get answers with `desk.py answers`.
- Report to the user in one line per application.

## Commands
| Need | Command |
|---|---|
| Overview | `python desk.py status` |
| What to apply to | `python desk.py next [-s <sheet>] [-n 8] [--sort fit\|deadline\|posted] [--flagged]` |
| One listing | `python desk.py show <id>` / `python desk.py brief <id>` |
| Recruiter email | `python desk.py reach <id>` / `reach <id> send` (shows it) / `reach <id> approve` / `reach status` / `mailout` |
| Referral | `python desk.py reach <id> note <FirstName>` / `reach <id> referral "<Full Name>" <url>` |
| Record the outcome | `python desk.py mark <id> applied "how, which resume"` / `skipped "why"` / `interview` / `offer` / `rejected` / `closed` / `todo` |
| A posting found in the browser (LinkedIn etc.) | `python desk.py add <url> "<company>" "<role>" [--location ..] [--stipend ..]` |
| Saved form answers | `python desk.py answers [key]` |
| Resume to upload | `python desk.py resume <sheet>` |
| New listings now | `python desk.py refresh --new-only` (a few minutes; only if asked, since it also runs every 3 hours by itself) |
| Latest refresh | `python desk.py report` |

`<id>` is the 6-character id from `next`. `<sheet>` is a role name or its shortcut (`swe`, `da`, `cyb` for the example roles, otherwise the
initials or first word of the role, like `pd` for Product Design); a wrong one prints the list.

## Next batch
1. `desk.py next` (with the sheet the user named). Propose 5-8, with deadlines and High fit first. Mention any FEE,
   flagged or check-post marks.
2. For each, one at a time:
   a. Run `desk.py brief <id>`. If it's closed, mentions a fee or is PRO-only, mark it skipped with the reason and move on.
      If it needs relocation, office days, exclusivity, or skills the user lacks (see `answers`), say so and let them decide.
   b. Open the posting in Claude in Chrome (that's where the user's logins are). If Chrome isn't connected, ask them to reconnect.
   c. Upload the resume from `desk.py resume <sheet>` through the page's file input. Never click an upload button,
      because it opens a native file picker. With no file input (LinkedIn, some career sites), ask the user to upload it.
   d. Fill in only answers from `desk.py answers`. Anything on its "always ask" list is the user's to decide: stop and ask.
   e. Draft written answers only from the user's real resume and projects, in their voice
      (formal grammar; follow any writing-style notes the user has given you). Show the exact text and wait for an OK.
   f. Untick job-alert and follow-company boxes. Submit only after the user has OK'd this batch, or this form if it has written answers.
   g. Confirm on the site that it went through, then `desk.py mark <id> applied "<how, resume>"`.
      That also looks for a recruiter email and prints a `Recruiter:` line; report it in the same one-line update.
   h. Reach out, once per company:
      - **Recruiter draft made:** run `desk.py reach <id> send` (it only shows the email), paste To, subject, attachment and
        text to the user, and after their OK for that email run `desk.py reach <id> approve`. Approved emails go out
        together at 9:00 AM IST (`desk.py mailout`, run daily by Task Scheduler), from the main Gmail (GMAIL_ADDRESS in
        secrets.env) with the resume attached. Use `send --yes` (immediate) only if the user asks for that email now. You may improve the draft in Gmail Drafts first,
        using only the `wins` in answers.json and the brief.
      - **No recruiter address:** ask an employee for a referral on LinkedIn in the user's Chrome. Open the posting (or the
        company's People page), pick one person on the relevant team, school alumni first ("People you can reach out
        to"). Run `desk.py reach <id> note <FirstName>` for the connection note (max 200 characters) and the follow-up
        message. Show both; after the user's OK, send the connection request with the note, then log it with
        `desk.py reach <id> referral "<Full Name>" <profile url>`. When they accept, send the follow-up message with the
        resume from `desk.py resume <sheet>` attached, again after an OK. If LinkedIn won't allow a note (free accounts get
        a few a month), send the request without one and put the ask in the follow-up.
      - Never guess an email address (firstname@company...), never message more than one person per company, and
        never send anything the user hasn't seen and OK'd.
   i. Wait a few seconds before the next one. Never apply in parallel.
3. If a posting goes to a company careers page, run `python ats.py detect <url>`. If it's Greenhouse, Lever or Ashby,
   offer to add the company to `company_boards` in config.json.

## "Search" means every source
When the user says "search" (or "fetch new jobs", "find more"), sweep all of these, add the finds, then report counts per source:
1. `python desk.py refresh --new-only` (Internshala, Wellfound, Hacker News and the `company_boards` in config.json).
2. LinkedIn in the user's Chrome, one results page at a time (see LinkedIn below): each role's "<role> intern" search for the
   configured city, past week, then the same with the remote filter. Add each find with `desk.py add <url> ... -s <sheet> --note`.
3. Remote job boards with public APIs (RemoteOK, Jobicy, Himalayas) through `common.fetch`, which checks robots.txt. Keep only
   internships open worldwide or in the user's country or region; many "remote" roles are US- or EU-only.
4. Company career portals: run `python ats.py test <ats> <id>` on new candidates and add the ones that answer to `company_boards`.
   Workday sites rate-limit scripts (HTTP 429), so look at those in Chrome instead.
Skip companies that post dozens of near-identical internships or charge for "training"; note doubtful ones with `--note`.

## LinkedIn
Never crawl LinkedIn or call its private API (robots.txt blocks automated tools). Postings come from LinkedIn's alert
emails (`linkedin_mail.py`, once the user has set up `secrets.env`) or from browsing in the user's Chrome when asked,
one page at a time, adding finds with `desk.py add`.

## Never
- Pay anything, buy Internshala PRO, or enter card details.
- Type passwords or OTPs, or create accounts. The user does those.
- Claim experience the user doesn't have, or invent numbers.
- Solve CAPTCHAs. Stop and hand over.

## If tokens run out
The user can carry on alone: double-click `Open AutoIntern.bat`, go to **Apply**. It's the same queue, briefs,
answers and checklist, and it writes to the same sheet.
