# Recruiter Email Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When a listing is marked applied, find a public company email (free sources only), write a draft built from the user's real wins, and save it to Gmail Drafts (or an .eml file) for the user to send.

**Architecture:** One new module, `recruiter.py`, holds everything: extraction and ranking (pure), fetching and finding (network injected), drafting (pure), saving (IMAP injected), and a small JSON store with the `reach(row)` entry point. `desk.py`, `server.py`, the dashboard and the Setup page call `reach`. The sheet is not changed.

**Tech Stack:** Python standard library (urllib, urllib.robotparser, html.parser/re, imaplib, email), pytest, the existing vanilla-JS dashboard.

**Spec:** `docs/superpowers/specs/2026-12-20-recruiter-email-design.md`

## Global Constraints

- Free public sources only: the posting text, then the company's own website. No paid or account-based finder, no guessed addresses, no LinkedIn.
- AutoIntern never sends. It saves to `[Gmail]/Drafts` or writes `outbox/<id>.eml`.
- Every fetch obeys robots.txt and the polite delay (`CFG["delay_seconds"]`); at most 5 pages per company site; 10 s timeout; 2 MB cap.
- One email per company; nothing for a listing with a fee flag or a Caution value; low-confidence addresses are recorded, never drafted.
- Email body: built only from the `wins` bank and the brief; no em dash (—), semicolon, colon or exclamation mark in the body; about 120 words.
- Standard library only, no new dependencies.
- `recruiter.json`, `outbox/`, `answers.json`, `secrets.env` stay git-ignored.
- Commits authored by Jitvan, no co-author line.

## Review Focus

1. Company names that differ only by suffix or case ("KidsNeuron", "Kidsneuron Pvt. Ltd.") must count as the same company for the one-per-company rule. (Test in Task 5.)
2. Obfuscated addresses on company sites ("hr [at] acme [dot] in", "hr(at)acme.in") should be found like plain ones. (Test in Task 1.)
3. An Internshala posting with no "Website" link must end as `none` with why "no website", not an exception. (Test in Task 2.)
4. A wrong or revoked Gmail app password must fall back to the .eml file and say why, not lose the draft. (Test in Task 4.)
5. A resume path that no longer exists must still produce a draft, marked "resume not attached". (Test in Task 4.)

---

### Task 1: Extract, filter and rank addresses

**Files:**
- Create: `recruiter.py`
- Test: `tests/test_recruiter.py`

**Interfaces:**
- Produces:
  - `extract_emails(html: str) -> list[str]`: lowercase, de-duplicated, in page order; reads `mailto:` hrefs, plain text and the `[at]`/`(at)`/` at ` + `[dot]`/`(dot)` forms.
  - `domain_of(url_or_email: str) -> str`: registrable-ish host without `www.` (`"https://www.acme.in/x"` → `"acme.in"`, `"hr@mail.acme.in"` → `"mail.acme.in"`).
  - `usable(email: str, site_domain: str | None, on_company_site: bool) -> bool`
  - `rank(email: str) -> tuple[str, int]`: (confidence, score), higher score is better.
  - `pick(cands: list[tuple[str, str]], from_posting: bool) -> dict | None`: cands are (email, source_url); returns `{"email", "source", "confidence"}` for the best, or None.
- Constants: `PLATFORM_DOMAINS` (at least internshala.com, linkedin.com, greenhouse.io, lever.co, ashbyhq.com, wellfound.com, ycombinator.com, google.com, sentry.io, wix.com, example.com), `HIRING = ("hr", "careers", "career", "jobs", "job", "recruit", "talent", "hiring", "people")`, `GENERAL = ("hello", "contact", "info", "team", "office", "admin")`, `LOW = ("support", "sales", "billing", "help")`.

- [ ] **Step 1: Write the failing tests**

```python
import recruiter as rc

def test_extract_mailto_text_and_obfuscated():
    html = ('<a href="mailto:HR@Acme.in?subject=x">Mail</a> write to careers@acme.in or '
            'jobs [at] acme [dot] in, team(at)acme(dot)in. logo@2x.png noreply@acme.in')
    assert rc.extract_emails(html) == ["hr@acme.in", "careers@acme.in", "jobs@acme.in", "team@acme.in", "noreply@acme.in"]

def test_usable_filters():
    assert rc.usable("hr@acme.in", "acme.in", True)
    assert not rc.usable("complaints@internshala.com", "acme.in", False)
    assert not rc.usable("noreply@acme.in", "acme.in", True)
    assert not rc.usable("no-reply@acme.in", "acme.in", True)
    assert rc.usable("acme.hr@gmail.com", "acme.in", True)        # listed on the company's own site
    assert not rc.usable("someone@other.com", "acme.in", False)    # other domain, not on the company site
    assert rc.usable("hr@acme.in", None, False)                     # printed in the posting, no site known

def test_rank_orders_mailboxes():
    assert rc.rank("hr@acme.in")[0] == "high"
    assert rc.rank("priya@acme.in")[0] == "medium"
    assert rc.rank("hello@acme.in")[0] == "medium"
    assert rc.rank("support@acme.in")[0] == "low"
    assert rc.rank("careers@acme.in")[1] > rc.rank("priya@acme.in")[1] > rc.rank("info@acme.in")[1] > rc.rank("sales@acme.in")[1]

def test_pick_best_and_posting_is_high():
    got = rc.pick([("info@acme.in", "https://acme.in/"), ("careers@acme.in", "https://acme.in/careers")], from_posting=False)
    assert got == {"email": "careers@acme.in", "source": "https://acme.in/careers", "confidence": "high"}
    assert rc.pick([("priya@acme.in", "posting")], from_posting=True)["confidence"] == "high"
    assert rc.pick([], from_posting=False) is None
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'recruiter'`

- [ ] **Step 3: Implement the five functions in `recruiter.py`**

Rank scores: hiring local-part 30, a named person (local part with no digits, not in GENERAL or LOW) 20, GENERAL 10, LOW 0. Confidence: hiring → high, named or general → medium, LOW → low. `pick` with `from_posting=True` upgrades medium to high (an address printed in the posting was put there for applicants). Image-like matches (local part or domain ending `.png/.jpg/.jpeg/.gif/.svg/.webp`, or `@2x`) are dropped by `extract_emails`; `noreply` forms are dropped by `usable`.

- [ ] **Step 4: Run to verify they pass**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add recruiter.py tests/test_recruiter.py
git commit -m "Recruiter email: extract, filter and rank addresses"
```

### Task 2: Fetch politely and find an address for a listing

**Files:**
- Modify: `recruiter.py`
- Test: `tests/test_recruiter.py`

**Interfaces:**
- Consumes: Task 1 functions; `common.CFG["delay_seconds"]`.
- Produces:
  - `fetch_html(url: str, polite: bool = True) -> str | None`: raw HTML, or None when robots.txt disallows, the status is not 200, or the request fails. Uses `urllib.robotparser.RobotFileParser` on `<scheme>://<host>/robots.txt` (cached per host for the run), a browser User-Agent, 10 s timeout, reads at most 2 MB.
  - `company_site(row: dict, posting_html: str | None) -> str | None`: Internshala: the `href` of the anchor whose text is "Website" inside the "About <company>" block. A `desk.py add` row whose link is not a job board: `scheme://host/` of the link. Otherwise None.
  - `find(row: dict, fetch=fetch_html, hn_text=None) -> dict`: `{"email", "source", "confidence"}` or `{"email": None, "why": str}`. Order: posting text (Internshala HTML from `fetch(row["link"])`; HN text via `hn_text(row)` defaulting to the brief's HN reader text; `desk.py add` page), then the company site home page plus up to 4 linked pages whose path matches `/(careers?|jobs|contact(-us)?|about)` (same host only).
  - `why` values used here: `"no website"`, `"robots.txt blocks the site"`, `"no address on the posting or site"`.

- [ ] **Step 1: Write the failing tests**

```python
PAGES = {
  "https://internshala.com/internship/detail/x1": '<div>About Acme</div><a href="https://www.acme.in">Website</a>',
  "https://www.acme.in/": '<a href="/careers">Careers</a><a href="https://twitter.com/acme">t</a> info@acme.in',
  "https://www.acme.in/careers": 'Write to careers@acme.in',
}
fake = lambda url, polite=True: PAGES.get(url)

def test_find_walks_posting_then_site():
    row = {"id": "x1", "company": "Acme", "link": "https://internshala.com/internship/detail/x1"}
    assert rc.find(row, fetch=fake) == {"email": "careers@acme.in", "source": "https://www.acme.in/careers", "confidence": "high"}

def test_find_uses_address_printed_in_posting_first():
    pages = dict(PAGES); pages["https://internshala.com/internship/detail/x1"] += " Send CVs to priya@acme.in"
    row = {"id": "x1", "company": "Acme", "link": "https://internshala.com/internship/detail/x1"}
    got = rc.find(row, fetch=lambda u, polite=True: pages.get(u))
    assert got["email"] == "priya@acme.in" and got["confidence"] == "high" and got["source"] == row["link"]

def test_no_website_link():
    row = {"id": "x2", "company": "Nolink", "link": "https://internshala.com/internship/detail/x2"}
    got = rc.find(row, fetch=lambda u, polite=True: "<div>About Nolink</div><p>We build things</p>" if "x2" in u else None)
    assert got == {"email": None, "why": "no website"}

def test_robots_refusal(monkeypatch):
    class RP:
        def __init__(self, *_): pass
        def set_url(self, u): pass
        def read(self): pass
        def can_fetch(self, ua, u): return False
    monkeypatch.setattr(rc.urllib.robotparser, "RobotFileParser", RP)
    rc._ROBOTS.clear()
    assert rc.fetch_html("https://blocked.example.org/", polite=False) is None
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: the 4 new tests FAIL with `AttributeError` (no `find` / `fetch_html` / `_ROBOTS`)

- [ ] **Step 3: Implement `fetch_html`, `company_site`, `find`** (module-level `_ROBOTS: dict[str, RobotFileParser | None]` cache). When the site's home page returns None because robots.txt blocks it, `why` is `"robots.txt blocks the site"`.

- [ ] **Step 4: Run to verify they pass**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git add recruiter.py tests/test_recruiter.py
git commit -m "Recruiter email: polite fetch and find from posting, then company site"
```

### Task 3: Wins bank and the draft

**Files:**
- Modify: `recruiter.py`, `answers.example.json`
- Modify (personal, not committed): `answers.json` — add a `name` answer and a `wins` list filled from Jitvan's real resume content (Think Stack, Checkpoint, Peora website and serverless function, rider-fleet LP model, PM2.5 sampling study, AutoIntern, face-liveness research, behavioural analytics platform), each with tags.
- Test: `tests/test_recruiter.py`

**Interfaces:**
- Produces:
  - `match_wins(brief: dict, wins: list[dict], n: int = 2) -> list[tuple[str | None, dict]]`: (need phrase, win). Words come from `brief["work"]` lines and `brief["skills_asked"]`; a win scores the number of its tags found (whole word, case-insensitive) in those words; the need phrase is the first `skills_asked` item, else the first work line (trimmed to 60 characters), that contains a matching tag. Ties keep file order. With no overlap, the first n wins with need None.
  - `draft(row: dict, brief: dict, answers: dict) -> dict`: `{"subject", "body"}`. `answers` is the parsed `answers.json`. Name, phone and LinkedIn from answer keys `name`, `phone`, `linkedin`; raises `ValueError("Add a 'name' answer in answers.json")` when `name` is missing.
- Win shape: `{"tags": [str], "line": str, "link": str | None}`; `line` is first person past tense without the leading "I".

Subject: `f"{role} application, {name}"`. Body (exact copy; bracketed parts conditional):

```
Dear {company} team,

I applied for the {role} role[ on {source}] today and wanted to write to you directly as well. [Your posting mentions {need1}, and I|I] {line1}[ ({link1})]. [I also {line2}[ ({link2})].]

I have attached my resume, and I would be glad to talk whenever it suits you.

Regards,
{name}
{phone}
{linkedin}
```

`source` is `row["source"]` when it is Internshala, Hacker News or Wellfound, otherwise the phrase is left out.

- [ ] **Step 1: Write the failing tests**

```python
WINS = [{"tags": ["react", "website"], "line": "built a company website in React.js", "link": "peora.vercel.app"},
        {"tags": ["python", "fastapi"], "line": "built a FastAPI backend in Python", "link": None},
        {"tags": ["sql", "excel"], "line": "tracked production data in Excel", "link": None}]
ANS = {"answers": [{"key": "name", "answer": "Jitvan Chadha"}, {"key": "phone", "answer": "+91 1"},
                   {"key": "linkedin", "answer": "linkedin.com/in/x"}], "wins": WINS}
BRIEF = {"work": ["Build features with Python and FastAPI"], "skills_asked": ["React", "Python"]}
ROW = {"company": "Acme", "role": "Web Developer Intern", "source": "Internshala"}

def test_match_wins_picks_overlap_and_need():
    got = rc.match_wins(BRIEF, WINS)
    assert [w["line"] for _, w in got] == ["built a company website in React.js", "built a FastAPI backend in Python"]
    assert got[0][0] == "React"

def test_match_wins_no_overlap():
    assert rc.match_wins({"work": ["Make tea"], "skills_asked": []}, WINS) == [(None, WINS[0]), (None, WINS[1])]

def test_draft_copy_and_style():
    d = rc.draft(ROW, BRIEF, ANS)
    assert d["subject"] == "Web Developer Intern application, Jitvan Chadha"
    assert d["body"].startswith("Dear Acme team,\n\nI applied for the Web Developer Intern role on Internshala today")
    assert "Your posting mentions React, and I built a company website in React.js (peora.vercel.app)." in d["body"]
    assert "I also built a FastAPI backend in Python." in d["body"]
    body = d["body"]
    assert not any(ch in body for ch in "—;:!")
    assert len(body.split()) <= 140

def test_draft_needs_name():
    import pytest
    with pytest.raises(ValueError):
        rc.draft(ROW, BRIEF, {"answers": [], "wins": WINS})
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: the 4 new tests FAIL with `AttributeError`

- [ ] **Step 3: Implement `match_wins` and `draft`; add a `wins` example (two generic entries) and a `name` answer to `answers.example.json`; fill Jitvan's `answers.json` from real resume facts only.**

- [ ] **Step 4: Run to verify they pass**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: 12 passed

- [ ] **Step 5: Commit** (answers.json is git-ignored and is not added)

```bash
git add recruiter.py answers.example.json tests/test_recruiter.py
git commit -m "Recruiter email: wins bank and draft in the user's voice"
```

### Task 4: Save the draft to Gmail or an .eml file

**Files:**
- Modify: `recruiter.py`, `secrets.example.env`, `.gitignore`
- Test: `tests/test_recruiter.py`

**Interfaces:**
- Consumes: `linkedin_mail.settings()` (returns the `secrets.env` dict) and `linkedin_mail.configured()`.
- Produces:
  - `build_message(d: dict, to: str, sender: str | None, attachment: str | None) -> tuple[EmailMessage, str | None]`: second value is `"resume not attached"` when `attachment` is None or missing on disk, else None. Sets `Message-ID` with `email.utils.make_msgid(domain="autointern.local")`, `Subject`, `To`, `From` when known, plain-text body, PDF attached as `application/pdf` with its file name.
  - `save_draft(msg: EmailMessage, rid: str, settings: dict | None, imap=imaplib.IMAP4_SSL) -> dict`: `{"where": "gmail"}` after `imap("imap.gmail.com", 993).login(addr, pw)` and `.append("[Gmail]/Drafts", "\\Draft", None, msg.as_bytes())`; on no settings or any `imaplib.IMAP4.error`/`OSError`, writes `OUTBOX / f"{rid}.eml"` and returns `{"where": "eml", "path": str, "why": "Gmail not set up" | "Gmail refused the login"}`.
- Constants: `OUTBOX = HERE / "outbox"`, `DRAFTS = "[Gmail]/Drafts"`, `SENT = "[Gmail]/Sent Mail"`.
- `.gitignore`: add `outbox/` and `recruiter.json`.
- `secrets.example.env`: replace the "It only lets this script read your inbox" line with: an app password gives full access to the mailbox; AutoIntern uses it only to read LinkedIn alert emails and to save drafts, never to send; delete it at the same page any time.

- [ ] **Step 1: Write the failing tests**

```python
import imaplib
from email import message_from_bytes

D = {"subject": "S", "body": "Hello"}

def test_build_message_attaches_pdf(tmp_path):
    pdf = tmp_path / "cv.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    msg, warn = rc.build_message(D, "hr@acme.in", "me@gmail.com", str(pdf))
    assert warn is None and msg["To"] == "hr@acme.in" and msg["Message-ID"]
    assert [p.get_filename() for p in msg.iter_attachments()] == ["cv.pdf"]

def test_missing_resume_still_drafts(tmp_path):
    msg, warn = rc.build_message(D, "hr@acme.in", None, str(tmp_path / "gone.pdf"))
    assert warn == "resume not attached" and list(msg.iter_attachments()) == []

class FakeImap:
    calls = []
    def __init__(self, host, port): pass
    def login(self, a, p): FakeImap.calls.append(("login", a))
    def append(self, box, flags, when, data): FakeImap.calls.append(("append", box, flags)); return ("OK", [b""])
    def logout(self): pass

def test_save_to_gmail_drafts():
    msg, _ = rc.build_message(D, "hr@acme.in", "me@gmail.com", None)
    got = rc.save_draft(msg, "x1", {"GMAIL_ADDRESS": "me@gmail.com", "GMAIL_APP_PASSWORD": "p"}, imap=FakeImap)
    assert got == {"where": "gmail"} and ("append", "[Gmail]/Drafts", "\\Draft") in FakeImap.calls

def test_bad_password_falls_back_to_eml(tmp_path, monkeypatch):
    class Refuse(FakeImap):
        def login(self, a, p): raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")
    monkeypatch.setattr(rc, "OUTBOX", tmp_path)
    msg, _ = rc.build_message(D, "hr@acme.in", "me@gmail.com", None)
    got = rc.save_draft(msg, "x1", {"GMAIL_ADDRESS": "me@gmail.com", "GMAIL_APP_PASSWORD": "bad"}, imap=Refuse)
    assert got["where"] == "eml" and got["why"] == "Gmail refused the login"
    assert message_from_bytes((tmp_path / "x1.eml").read_bytes())["To"] == "hr@acme.in"

def test_no_settings_writes_eml(tmp_path, monkeypatch):
    monkeypatch.setattr(rc, "OUTBOX", tmp_path)
    msg, _ = rc.build_message(D, "hr@acme.in", None, None)
    assert rc.save_draft(msg, "x2", None)["why"] == "Gmail not set up"
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: the 5 new tests FAIL with `AttributeError`

- [ ] **Step 3: Implement `build_message` and `save_draft`; update `.gitignore` and `secrets.example.env`.**

- [ ] **Step 4: Run to verify they pass**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: 17 passed

- [ ] **Step 5: Commit**

```bash
git add recruiter.py tests/test_recruiter.py .gitignore secrets.example.env
git commit -m "Recruiter email: save to Gmail Drafts, .eml fallback, honest app-password note"
```

### Task 5: Store, rules and `reach(row)`

**Files:**
- Modify: `recruiter.py`
- Test: `tests/test_recruiter.py`

**Interfaces:**
- Consumes: Tasks 1-4; `brief.brief(row)`; `common.CFG["resumes"][row["sheet"]]`; the parsed `answers.json`.
- Produces:
  - `STORE = HERE / "recruiter.json"`; `load_store() -> dict`, `save_store(d: dict) -> None` (keyed by listing id).
  - `norm_company(name: str) -> str`: lowercase, drop punctuation and the suffixes pvt, private, ltd, limited, llp, inc, llc, technologies, solutions, india (as whole words), collapse spaces.
  - `already_emailed(store: dict, company: str, rid: str) -> bool`: another id with the same `norm_company` has status `drafted` or `sent`.
  - `reach(row: dict, *, find_fn=find, brief_fn=brief.brief, save_fn=save_draft, settings=None, answers=None, store_path=None) -> dict`: the stored entry `{"company", "email", "source", "confidence", "status", "at", "why", "where", "warn"}`.
    Rules in order: not applied → why "not applied yet" (status none); Caution value or brief fee → "fee or caution flag"; `already_emailed` → "already emailed this company"; find returns no email → its why; confidence low → status found, why "low confidence"; otherwise draft, build, save, status drafted. Re-running on the same id replaces that id's entry.
  - `check_sent(store: dict, settings: dict | None, imap=imaplib.IMAP4_SSL) -> int`: for entries `drafted` in Gmail with a `message_id`, `select(SENT, readonly=True)` and `search(None, 'HEADER', 'Message-ID', mid)`; marks hits `sent`, returns how many changed. Store each draft's Message-ID as `message_id` in `reach`.
  - `mark_sent(rid: str, store_path=None) -> dict`.

- [ ] **Step 1: Write the failing tests**

```python
def _row(**kw):
    r = {"id": "a1", "company": "KidsNeuron", "role": "Web Developer Intern", "sheet": "Software Developer",
         "source": "Internshala", "applied": True, "caution": None, "link": "https://internshala.com/internship/detail/a1"}
    r.update(kw); return r

FOUND = lambda row: {"email": "hr@kidsneuron.com", "source": "https://kidsneuron.com/careers", "confidence": "high"}
BRIEF_OK = lambda row: {"work": ["React"], "skills_asked": ["React"], "fee": False}
SAVED = lambda msg, rid, settings: {"where": "gmail"}

def test_norm_company_variants():
    assert rc.norm_company("KidsNeuron") == rc.norm_company("Kidsneuron Pvt. Ltd.") == "kidsneuron"

def test_reach_drafts_and_records(tmp_path):
    e = rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=tmp_path / "r.json")
    assert e["status"] == "drafted" and e["email"] == "hr@kidsneuron.com" and e["where"] == "gmail"
    assert rc.load_store(tmp_path / "r.json")["a1"]["status"] == "drafted"

def test_one_email_per_company(tmp_path):
    p = tmp_path / "r.json"
    rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    e = rc.reach(_row(id="a2", company="Kidsneuron Pvt Ltd"), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    assert e["status"] == "none" and e["why"] == "already emailed this company"

def test_rules_block(tmp_path):
    p = tmp_path / "r.json"
    kw = dict(find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    assert rc.reach(_row(applied=False), **kw)["why"] == "not applied yet"
    assert rc.reach(_row(caution="FEE"), **kw)["why"] == "fee or caution flag"
    low = lambda row: {"email": "support@x.in", "source": "s", "confidence": "low"}
    e = rc.reach(_row(id="b1", company="X"), **{**kw, "find_fn": low})
    assert (e["status"], e["why"]) == ("found", "low confidence")

def test_check_sent_marks_hits():
    class Box:
        def __init__(self, *a): pass
        def login(self, *a): pass
        def select(self, box, readonly=False): return ("OK", [b"1"])
        def search(self, charset, *crit): return ("OK", [b"7"] if crit[-1] == "<m1@autointern.local>" else [b""])
        def logout(self): pass
    store = {"a1": {"status": "drafted", "where": "gmail", "message_id": "<m1@autointern.local>"},
             "a2": {"status": "drafted", "where": "gmail", "message_id": "<m2@autointern.local>"}}
    assert rc.check_sent(store, {"GMAIL_ADDRESS": "a", "GMAIL_APP_PASSWORD": "b"}, imap=Box) == 1
    assert store["a1"]["status"] == "sent" and store["a2"]["status"] == "drafted"
```

`load_store` and `save_store` take an optional path argument (default `STORE`) so tests never touch the real file.

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_recruiter.py -q`
Expected: the 5 new tests FAIL with `AttributeError`

- [ ] **Step 3: Implement store helpers, `norm_company`, `already_emailed`, `reach`, `check_sent`, `mark_sent`.**

- [ ] **Step 4: Run to verify they pass**

Run: `python -m pytest tests -q`
Expected: 45 passed (23 existing + 22 new)

- [ ] **Step 5: Commit**

```bash
git add recruiter.py tests/test_recruiter.py
git commit -m "Recruiter email: store, one-per-company and fee rules, reach() and sent check"
```

### Task 6: Wire it in (desk.py, server, dashboard, Setup, docs)

**Files:**
- Modify: `desk.py`, `server.py`, `ui/app.js`, `ui/setup.js`, `ui/style.css`, `setup_cfg.py`, `config.example.json`, `README.md`, `.claude/skills/next-batch/SKILL.md`
- Test: `tests/test_setup_cfg.py`

**Interfaces:**
- Consumes: `recruiter.reach`, `recruiter.load_store`, `recruiter.check_sent`, `recruiter.mark_sent`, `linkedin_mail.settings`.
- Config: `CFG.get("recruiter_email", {"enabled": True, "auto_on_apply": True})`; `config.example.json` gets that block.
- `setup_cfg.setup_view` adds `"recruiter_auto": bool`; `apply_setup` accepts `recruiter_auto` (bool, optional) and writes `cfg["recruiter_email"]["auto_on_apply"]`.
- `desk.py`:
  - `mark <id> applied` runs `reach` after marking when enabled and auto, unless `--no-reach`; prints one line: `Recruiter: <email> (<source host>, <confidence>) -> draft in Gmail` / `-> saved <path>` / `Recruiter: none (<why>)`.
  - `reach <id>` runs it now; `reach status` runs `check_sent` then lists entries one per line; `reach <id> sent` calls `mark_sent`.
- `server.py`:
  - `POST /api/mark` with action applied (or status Applied) starts `reach` in a daemon thread when enabled and auto; the response is unchanged.
  - `GET /api/reach` returns the store; `POST /api/reach {"id"}` starts `reach` in a thread and returns `{"started": true}`; `POST /api/reach/sent {"id"}` calls `mark_sent`.
  - At most one reach thread per listing id at a time.
- Dashboard: in a listing's detail and in the Apply view, a "Recruiter" line showing email (linked to its source page), status and why; a "Find recruiter email" button when there is no entry and the listing is applied; it polls `GET /api/reach` every 3 s for up to 90 s after starting.
- Setup page: one checkbox, "After I mark a job applied, look for a recruiter email and save a draft", bound to `recruiter_auto`.
- Skill: after `mark <id> applied`, report the Recruiter line; when a draft was made, Claude may rewrite it only from the `wins` bank and the brief, and never sends it.
- README: a "Recruiter email" section (what it does, free sources only, Drafts not send, how to set up `secrets.env`, how to turn it off).

- [ ] **Step 1: Write the failing test**

```python
def test_setup_round_trips_recruiter_auto():
    cfg = base_cfg()          # existing helper in tests/test_setup_cfg.py
    assert setup_cfg.setup_view(cfg, False)["recruiter_auto"] is True
    setup_cfg.apply_setup(cfg, {**payload_from(cfg), "recruiter_auto": False})   # existing helper
    assert cfg["recruiter_email"]["auto_on_apply"] is False
```

(Use whatever helpers the file already has for a base config and a full payload; add them if missing.)

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_setup_cfg.py -q`
Expected: FAIL with `KeyError: 'recruiter_auto'`

- [ ] **Step 3: Implement the setup_cfg change, then desk.py, server.py, dashboard, Setup checkbox, config example, README and skill.**

- [ ] **Step 4: Run the whole suite**

Run: `python -m pytest tests -q`
Expected: 46 passed

- [ ] **Step 5: Check it by hand on a copy (never the real sheet or Gmail)**

On a throwaway clone with a copy of the sheet and no `secrets.env`: `python desk.py reach <an applied Internshala id>` prints a Recruiter line and, when an address is found, writes `outbox/<id>.eml` that opens with the right To, Subject, body and PDF. In the dashboard on that clone, the Recruiter line and button appear and the Setup checkbox saves.

- [ ] **Step 6: Commit**

```bash
git add desk.py server.py ui/app.js ui/setup.js ui/style.css setup_cfg.py config.example.json README.md .claude/skills/next-batch/SKILL.md tests/test_setup_cfg.py
git commit -m "Recruiter email: desk.py reach, dashboard line and button, Setup checkbox, docs"
```
