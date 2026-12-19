# Recruiter email: design

Date: 2026-12-20. Branch: `recruiter-email` (cut from `setup-page`, which is not merged yet).

## Why

A portal application lands in a pile. A short, specific note to a real person at the company gets read. When
Jitvan applies, AutoIntern should look for a public email address at that company and prepare a note that says,
in plain words, "you need X, I already solved X, here is the result". Jitvan reads it and sends it.

## Goals

- When a listing is marked **applied**, look for a company email in free public sources only.
- If one is found, write a draft email built only from Jitvan's real wins, with the resume used for that
  application attached, and put it in Gmail **Drafts**.
- Show the outcome per listing: found, drafted, sent, or none (with the reason).
- Work for any open-source user: no paid service, no API key beyond their own Gmail app password.

## Non-goals

- Paid or account-based finder services (Hunter, Apollo and the like). Decided: free sources only.
- Sending email. AutoIntern never presses Send.
- Follow-ups, sequences, tracking pixels, read receipts.
- LinkedIn in any form (robots.txt blocks automated tools).

## Anti-goals (a failure even if it technically works)

- Mailing an address that was guessed (firstname@domain) or that belongs to a job board (complaints@internshala.com).
- An email that claims anything not in the wins bank, or reads like a mail merge.
- More than one email per company, or any email for a listing with a fee or caution flag.
- Hammering company sites: every fetch obeys robots.txt and the existing polite delay.

## Approaches considered

1. **Free public sources only (chosen).** Posting text, then the company's own website. Finds fewer addresses,
   costs nothing, needs no account, and every address has a source Jitvan can check.
2. Free sources plus an optional Hunter.io key. More hits, but an account and a key for every user. Rejected by Jitvan.
3. Pattern guessing plus SMTP verification. Unreliable, gets the sending account flagged as spam. Rejected.

## How it works

### 1. Finding an address (`recruiter.py`, `find(row)`)

In order, stopping at the first source that yields a usable address:

1. **The posting text.** Internshala, Hacker News "Who's Hiring" posts and postings added with `desk.py add`
   often print an email directly.
2. **The company website.** Its address comes from the posting's "Website" link (Internshala), or from the
   posting URL itself when it is the company's own site (`desk.py add`). Fetch the home page, then any of
   `/careers`, `/jobs`, `/contact`, `/contact-us`, `/about` that the home page links to, at most 5 pages.
   Collect `mailto:` links and plain-text addresses.

The existing `common.fetch` returns tag-stripped text, so link targets are lost. The finder uses its own
`fetch_html(url)`: same browser headers and polite delay, checks robots.txt with `urllib.robotparser`, 10 s
timeout, 2 MB cap.

**Filtering.** Drop: job-board and platform domains (internshala, linkedin, greenhouse, lever, ashby, wellfound,
ycombinator, google, sentry, wix, example), `noreply`/`no-reply`/`donotreply`, image-like matches (`x@2x.png`),
and addresses on a different domain from the website unless they appear on the company's own site (so a small
firm's Gmail address listed on its own contact page is kept, as with Sai Krishna).

**Ranking.** hr, careers, jobs, recruit, talent, hiring, people > founder/ceo/a named person > hello, contact,
info, team > support, sales. Keep the best one, plus its source (the page URL) and a confidence word:
`high` (hiring mailbox or printed in the posting), `medium` (named or general mailbox on the company site),
`low` (support or sales). Low-confidence addresses are recorded but not drafted.

### 2. Writing the draft (`recruiter.py`, `draft(row, found)`)

No language model inside the app, so it stays free and offline. A **wins bank** lives in `answers.json`
under a new `wins` key (git-ignored; `answers.example.json` gets a template). Each win:

```json
{"tags": ["react", "frontend", "website"],
 "line": "built Peora's company website in React.js along with a serverless function that emails every bulk-order enquiry to the team",
 "link": "peora.vercel.app"}
```

Matching: lowercase words of the posting's work list and skills (from `brief.py`) against each win's tags;
pick the two wins with the most overlap (ties go to the order in the file). The posting phrase that matched
names the need. With no overlap, the two first wins are used and the need sentence is dropped.

Template, in Jitvan's voice (writing-style profile: long plain sentences, no em dashes, semicolons, colons or
exclamation marks), about 120 words:

> Subject: {Role} application, {Name}
>
> Dear {Company} team,
>
> I applied for the {Role} role {on Internshala} today and wanted to write to you directly as well. Your posting
> mentions {need 1}, and I {win 1 line} ({link}). {Second sentence for win 2.}
>
> I have attached my resume, and I would be glad to talk whenever it suits you.
>
> Regards,
> {Name}, {phone}, {linkedin}

Name, phone and LinkedIn come from the existing `answers` in `answers.json`. The attachment is the PDF that
`desk.py resume <sheet>` returns.

When Claude runs a batch (the next-batch skill), it may rephrase the draft before it is saved, using only the
wins bank and the brief. The skill gets one rule added for that.

### 3. Saving the draft

- **Gmail set up** (`secrets.env` has `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD`, the same file
  `linkedin_mail.py` reads): IMAP `APPEND` the MIME message, with the PDF attached, to `[Gmail]/Drafts`.
  Jitvan opens Gmail, reads it, presses Send.
- **Not set up:** write `outbox/<id>.eml` (git-ignored). The dashboard and `desk.py` point to it; it opens in
  the default mail app.

`secrets.example.env` currently says the app password only lets the script read the inbox. That is not true
(an app password gives full mail access), so the comment is corrected to say what it can do and that AutoIntern
only reads alerts and saves drafts.

### 4. Tracking

A git-ignored `recruiter.json` keyed by listing id: `{company, email, source, confidence, status, at, why}`.
Status is `found`, `drafted`, `sent`, `none` (with `why`: "no website", "no address on site", "robots.txt",
"low confidence", "already emailed this company", "fee or caution flag"). One per company: before drafting,
check whether any entry with the same normalised company name is `drafted` or `sent`.
`sent` is set by `desk.py reach <id> sent`, or automatically when the draft's Message-ID shows up in
`[Gmail]/Sent Mail` the next time `desk.py reach status` or the dashboard checks.

The sheet itself is not changed (no new column), so existing sheets keep working.

### 5. Where Jitvan meets it

- `desk.py mark <id> applied "..."` runs find + draft right after marking (about 10-30 s because of polite
  delays) and prints one line, e.g. `Recruiter: hr@kidsneuron.com (company site, careers page), draft in Gmail`.
  `--no-reach` skips it.
- `desk.py reach <id>` runs it on demand; `desk.py reach status` lists every entry.
- Dashboard: marking applied starts the same job in the background; the listing shows a small "Recruiter" line
  with the address, its source link and the status, plus a "Find recruiter email" button for older applications.
- Config (`config.json`, `recruiter_email`): `enabled` (default true), `auto_on_apply` (default true).
  The Setup page gets one checkbox for `auto_on_apply`.

## Constraints

- Python standard library only for the new code (urllib, robotparser, imaplib, email). No new dependencies.
- Tests for: email extraction and filtering, ranking, the one-per-company rule, win matching, the template
  (no em dash, semicolon, colon in the body, or exclamation mark), the .eml fallback, and robots.txt refusal.
  Network and IMAP are faked in tests.
- Personal data (`recruiter.json`, `outbox/`, `answers.json`, `secrets.env`) stays git-ignored.

## Left to the builder

Exact regexes, the platform-domain list beyond the ones named, the page-discovery details, dashboard styling
within the existing UI, and how the background job reports progress.
