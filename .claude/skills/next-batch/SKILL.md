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
| Recruiter email | `python desk.py reach <id>` / `reach status` / `reach <id> sent` |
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
      If a draft was made, you may rewrite it in Gmail Drafts only from the `wins` list in `answers.json` and the brief.
      Never send it: Jitvan reads and sends it.
   h. Wait a few seconds before the next one. Never apply in parallel.
3. If a posting goes to a company careers page, run `python ats.py detect <url>`. If it's Greenhouse, Lever or Ashby,
   offer to add the company to `company_boards` in config.json.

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
