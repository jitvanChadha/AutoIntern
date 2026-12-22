"""Recruiter email: find a public company address (free sources only), draft a short note from the user's real wins,
and save it to Gmail Drafts or an .eml file. send() mails a draft only after Jitvan has seen it and said yes.

Used by desk.py (`mark <id> applied`, `reach`) and the dashboard. See docs/superpowers/specs/2026-12-20-recruiter-email-design.md.
"""
import html as _html
import os
import re
import threading
from urllib.parse import urlparse

PLATFORM_DOMAINS = ("internshala.com", "linkedin.com", "greenhouse.io", "lever.co", "ashbyhq.com", "wellfound.com",
                    "angel.co", "ycombinator.com", "workatastartup.com", "google.com", "gstatic.com", "sentry.io",
                    "sentry-next.wixpress.com", "wixpress.com", "wix.com", "example.com", "example.org", "domain.com",
                    "email.com", "yourdomain.com", "cloudflare.com", "w3.org", "schema.org", "facebook.com",
                    "twitter.com", "instagram.com", "naukri.com", "indeed.com", "glassdoor.com", "hn.algolia.com")
# Hiring systems and form hosts: never the company's own site, and their addresses are never the recruiter's.
ATS_HOSTS = ("workable.com", "smartrecruiters.com", "zohorecruit.com", "zohorecruit.in", "zoho.com", "zoho.in",
             "keka.com", "darwinbox.in", "darwinbox.com", "freshteam.com", "breezy.hr", "recruitee.com", "jobvite.com",
             "myworkdayjobs.com", "workday.com", "bamboohr.com", "teamtailor.com", "personio.de", "personio.com",
             "typeform.com", "forms.gle", "tally.so", "jotform.com", "notion.site", "hirist.tech", "iimjobs.com",
             "apna.co", "shine.com", "monster.com", "timesjobs.com", "rippling.com", "recruiterbox.com")
HIRING = ("hr", "careers", "career", "jobs", "job", "recruit", "talent", "hiring", "people")
GENERAL = ("hello", "contact", "info", "team", "office", "admin", "mail", "enquiry", "enquiries", "inquiry", "connect")
LOW = ("support", "sales", "billing", "help", "marketing", "press", "media", "privacy", "legal", "abuse", "webmaster",
       "service", "services", "care", "customercare", "customer", "feedback", "grievance", "complaints", "orders",
       "order", "accounts", "finance")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".css", ".js")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_AT = re.compile(r"\s*[\[\(\{]\s*at\s*[\]\)\}]\s*", re.I)
_DOT = re.compile(r"\s*[\[\(\{]\s*dot\s*[\]\)\}]\s*", re.I)
_NOREPLY = re.compile(r"^(no-?reply|do-?not-?reply|mailer-daemon|bounce)", re.I)
_PLACEHOLDER_DOM = re.compile(r"^(example|domain|company|yourcompany|yourdomain|email|mail|website|sample|test)\.[a-z.]+$", re.I)
_PLACEHOLDER_LOCAL = re.compile(r"^(you|your\.?name|name|first\.?name|firstname\.lastname|john\.?doe|jane\.?doe|user|username|email)$", re.I)


# ---------------------------------------------------------------- extract, filter, rank
def extract_emails(html):
    """Addresses in page order: mailto links, plain text, and 'hr [at] acme [dot] in' forms. Lowercase, no repeats."""
    text = _DOT.sub(".", _AT.sub("@", _html.unescape(html or "")))
    out = []
    for m in _EMAIL.finditer(text):
        e = re.sub(r"^(?:%[0-9a-f]{2})+", "", m.group(0).strip(".").lower())   # mailto:%20hr@... -> hr@...
        local, _, dom = e.partition("@")
        if not local or "." not in dom or not dom.rsplit(".", 1)[1].isalpha():
            continue
        if dom.endswith(IMAGE_EXT) or local.endswith(IMAGE_EXT) or "@2x" in e or "@3x" in e:
            continue
        if e not in out:
            out.append(e)
    return out


def domain_of(s):
    """'https://www.acme.in/x' -> 'acme.in'; 'hr@mail.acme.in' -> 'mail.acme.in'."""
    s = (s or "").strip().lower()
    host = s.rsplit("@", 1)[1] if "@" in s and "://" not in s else (urlparse(s if "://" in s else "http://" + s).hostname or "")
    return host[4:] if host.startswith("www.") else host


def _blocked_domain(dom):
    """Job boards, hiring systems and platforms (JOB_BOARDS is defined further down, with the fetcher)."""
    return any(dom == p or dom.endswith("." + p) for p in PLATFORM_DOMAINS + ATS_HOSTS + JOB_BOARDS)


def _same_site(dom, site):
    return dom == site or dom.endswith("." + site) or site.endswith("." + dom)


def usable(email, site_domain, on_company_site):
    """No job boards or platforms, no no-reply boxes. Another domain is allowed only when on_company_site is true;
    find() passes true for the posting itself too, since small companies often post a personal HR address there."""
    local, _, dom = email.partition("@")
    if _blocked_domain(dom):
        return False
    if _NOREPLY.match(local):
        return False
    if _PLACEHOLDER_DOM.match(dom) or _PLACEHOLDER_LOCAL.match(local):     # sample text from a page template
        return False
    if not site_domain or _same_site(dom, site_domain):
        return True
    return bool(on_company_site)


def _tokens(local):
    return [t for t in re.split(r"[._+-]", local.lower()) if t]


def rank(email):
    """(confidence, score): hiring mailbox > a named person > general mailbox > support or sales."""
    toks = _tokens(email.partition("@")[0])
    if any(t == w or (len(w) > 2 and t.startswith(w)) for t in toks for w in HIRING):
        return "high", 30
    if any(t in LOW for t in toks):
        return "low", 0
    if any(t in GENERAL for t in toks):
        return "medium", 10
    if not any(ch.isdigit() for ch in email.partition("@")[0]):
        return "medium", 20
    return "medium", 5


def pick(cands, from_posting):
    """cands: [(email, source)]. The best one as {email, source, confidence}, or None.
    An address printed in the posting was put there for applicants, so it counts as high confidence."""
    best = None
    for email, source in cands:
        conf, score = rank(email)
        if best is None or score > best[0]:
            best = (score, email, source, conf)
    if best is None:
        return None
    conf = "high" if from_posting and best[3] == "medium" else best[3]
    return {"email": best[1], "source": best[2], "confidence": conf}


# ---------------------------------------------------------------- polite fetching
import html as _html  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
import urllib.request  # noqa: E402
import urllib.robotparser  # noqa: E402
from urllib.parse import urljoin  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
MAX_BYTES = 2 * 1024 * 1024
MAX_SITE_PAGES = 5
JOB_BOARDS = ("internshala.com", "linkedin.com", "greenhouse.io", "lever.co", "ashbyhq.com", "wellfound.com",
              "angel.co", "ycombinator.com", "workatastartup.com", "naukri.com", "indeed.com", "glassdoor.com",
              "foundit.in", "unstop.com", "cutshort.io", "instahyre.com")
_SITE_PAGE = re.compile(r"^/(careers?|jobs|join(-us)?|work-with-us|contact(-us)?|about(-us)?)/?$", re.I)
_ROBOTS = {}   # "scheme://host" -> RobotFileParser, or None when robots.txt could not be read (then allowed)


def _get(url, limit):
    """(status, text) with a browser User-Agent; (0, '') on any failure."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.8"})
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read(limit)
            return r.status, raw.decode(r.headers.get_content_charset() or "utf-8", errors="ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def _robots(base):
    if base not in _ROBOTS:
        status, text = _get(base + "/robots.txt", 512 * 1024)
        rp = urllib.robotparser.RobotFileParser()
        if status == 200:
            rp.parse(text.splitlines())
        elif status in (401, 403):
            rp.parse(["User-agent: *", "Disallow: /"])
        else:              # missing or unreachable robots.txt: nothing is disallowed
            rp = None
        _ROBOTS[base] = rp
    return _ROBOTS[base]


def blocked(url):
    """True when robots.txt (already read for this host) disallows the URL."""
    p = urlparse(url)
    rp = _ROBOTS.get(f"{p.scheme}://{p.netloc}")
    return bool(rp) and not rp.can_fetch(UA, url)


def fetch_html(url, polite=True):
    """Raw HTML of a page, or None when robots.txt disallows it, the status isn't 200, or the request fails."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    rp = _robots(f"{p.scheme}://{p.netloc}")
    if rp and not rp.can_fetch(UA, url):
        return None
    if polite:
        from common import CFG
        time.sleep(random.uniform(*CFG.get("delay_seconds", [2, 4])))
    status, text = _get(url, MAX_BYTES)
    return text if status == 200 else None


# ---------------------------------------------------------------- finding
def _is_board(url):
    return _blocked_domain(domain_of(url))


def _home(url):
    p = urlparse(url if "://" in url else "https://" + url)
    return f"{p.scheme}://{p.netloc}/"


def _anchors(html):
    """[(href, inner text)] for every <a href> on the page."""
    return [(m.group(1), re.sub(r"<[^>]+>", " ", m.group(2)).strip())
            for m in re.finditer(r'<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', html or "", re.I | re.S)]


def company_site(row, posting_html):
    """The company's own site: the posting's 'Website' link, or the posting URL itself when it isn't a job board."""
    link = row.get("link") or ""
    if link and not _is_board(link):
        return _home(link)
    for href, text in _anchors(posting_html):
        if href.startswith("http") and not _is_board(href) and text.lower().startswith("website"):
            return _home(href)
    if "ycombinator.com" in link:   # Who's Hiring posts usually link the company site
        for href, _ in _anchors(posting_html):
            if href.startswith("http") and not _is_board(href) and domain_of(href) not in PLATFORM_DOMAINS:
                return _home(href)
    return None


def _hn_text(row):
    """The Who's Hiring comment's HTML (links kept), from the HN Algolia API."""
    m = re.search(r"item\?id=(\d+)", row.get("link") or "")
    if not m:
        return ""
    status, text = _get(f"https://hn.algolia.com/api/v1/items/{m.group(1)}", MAX_BYTES)
    try:
        return _html.unescape(json.loads(text).get("text") or "") if status == 200 else ""
    except ValueError:
        return ""


def find(row, fetch=fetch_html, hn_text=None):
    """{email, source, confidence} from the posting, then the company site; or {email: None, why}."""
    link = row.get("link") or ""
    posting = (hn_text or _hn_text)(row) if "news.ycombinator.com" in link else (fetch(link) if link else None)
    site = company_site(row, posting)
    site_dom = domain_of(site) if site else None
    cands = [(e, link) for e in extract_emails(posting) if usable(e, site_dom, True)]
    if cands:
        return pick(cands, from_posting=True)
    if not site:
        return {"email": None, "why": "no website"}
    home = site
    pages, seen, cands = [home], {home}, []
    i = 0
    while i < len(pages) and i < MAX_SITE_PAGES:
        url = pages[i]
        html = posting if url == link else fetch(url)
        i += 1
        if html is None:
            if url == home and blocked(home):
                return {"email": None, "why": "robots.txt blocks the site"}
            continue
        cands += [(e, url) for e in extract_emails(html) if usable(e, site_dom, True)]
        if url == home:
            for href, _ in _anchors(html):
                u = urljoin(home, href.split("#")[0])
                pu = urlparse(u)
                if domain_of(u) == site_dom and _SITE_PAGE.match(pu.path or "/") and u not in seen:
                    seen.add(u)
                    pages.append(u)
    got = pick(cands, from_posting=False)
    return got or {"email": None, "why": "no address on the posting or site"}


# ---------------------------------------------------------------- the draft
SOURCES = {"internshala": "Internshala", "hacker": "Hacker News", "hn": "Hacker News", "wellfound": "Wellfound"}


def _clean(s):
    """Scraped text made safe for the body: no URLs, colons, semicolons, dashes, pipes or exclamation marks."""
    s = re.sub(r"https?://\S+|www\.\S+", " ", str(s or ""))
    s = re.sub(r"\s*[\u2014\u2013|;]\s*", ", ", s).replace(":", " ").replace("!", "")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"(\s*,\s*)+", ", ", s)
    return s.strip(" ,.")


def _has(text, tag):
    return re.search(rf"(?<![a-z0-9]){re.escape(tag.lower())}(?![a-z0-9])", text) is not None


def match_wins(brief, wins, n=2):
    """[(need phrase or None, win)]: the n wins whose tags overlap the posting most, shown in the file's order."""
    asked = [str(s) for s in brief.get("skills_asked") or []]
    work = [str(s) for s in brief.get("work") or []]
    text = " ".join(asked + work).lower()
    scored = [(sum(_has(text, t) for t in w.get("tags", [])), i) for i, w in enumerate(wins)]
    top = sorted(i for s, i in sorted(scored, key=lambda x: (-x[0], x[1]))[:n] if s > 0)
    if not top:
        return [(None, w) for w in wins[:n]]
    out = []
    for i in top:
        tags = [t for t in wins[i].get("tags", []) if _has(text, t)]
        need = next((_clean(a) for a in asked for t in tags if _has(a.lower(), t)), None)
        if need is None:
            line = next((_clean(l) for l in work for t in tags if _has(l.lower(), t)), None)
            need = line if line and "," not in line and len(line.split()) <= 8 else None   # lists and long lines read badly
        if need and len(need.split()) > 6:
            need = None
        out.append((need, wins[i]))
    return out


_LEGAL = re.compile(r"(?:[\s,]+(?:pvt\.?|private|ltd\.?|limited|llp|inc\.?|llc|opc|co\.))+\s*$", re.I)


def display_company(name):
    """'Finflock Systems Private Limited' -> 'Finflock Systems' (for the greeting)."""
    name = (name or "").strip()
    return _LEGAL.sub("", name).strip(" ,.") or name


def _answer(answers, key):
    return next((a.get("answer") for a in answers.get("answers", []) if a.get("key") == key), None)


def _clause(win):
    link = re.sub(r"^https?://", "", win.get("link") or "").rstrip("/")
    return _clean(win["line"]) + (f" ({link})" if link else "")


def draft(row, brief, answers):
    """{subject, body}: a short note built only from the wins bank and the brief. No colons, semicolons, dashes or '!'."""
    name = _answer(answers, "name")
    if not name:
        raise ValueError("Add a 'name' answer in answers.json")
    wins = answers.get("wins") or []
    if not wins:
        raise ValueError("Add your wins to answers.json (the 'wins' list) so the email has something real to say")
    role = _clean(row.get("role")) or "internship"
    company = display_company(_clean(row.get("company"))) or "hiring"
    src = next((v for k, v in SOURCES.items() if k in (row.get("source") or "").lower()), None)
    picks = match_wins(brief or {}, wins)
    need, first = picks[0]
    lead = f"Your posting mentions {need}, and I" if need else "I"
    para = (f"I applied for the {role} role{' on ' + src if src else ''} today and wanted to write to you directly "
            f"as well. {lead} {_clause(first)}.")
    if len(picks) > 1:
        para += f" I also {_clause(picks[1][1])}."
    sign = "\n".join(x for x in (name, _answer(answers, "phone"), _answer(answers, "linkedin")) if x)
    body = (f"Dear {company} team,\n\n{para}\n\nI have attached my resume, and I would be glad to talk whenever it "
            f"suits you.\n\nRegards,\n{sign}\n")
    return {"subject": f"{role} application, {name}", "body": body}


# ---------------------------------------------------------------- saving (never sending)
import imaplib  # noqa: E402
from email.message import EmailMessage  # noqa: E402
from email.utils import make_msgid  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
OUTBOX = HERE / "outbox"
DRAFTS = "[Gmail]/Drafts"
SENT = "[Gmail]/Sent Mail"


def build_message(d, to, sender, attachment):
    """(message, warning). The resume is attached when the file exists; otherwise warning = 'resume not attached'."""
    msg = EmailMessage()
    msg["Subject"], msg["To"] = d["subject"], to
    if sender:
        msg["From"] = sender
    msg["Message-ID"] = make_msgid(domain="autointern.local")
    msg["X-Unsent"] = "1"          # mail apps open an .eml with this header as a draft to send
    msg.set_content(d["body"])
    p = Path(attachment) if attachment else None
    if not p or not p.is_file():
        return msg, "resume not attached"
    msg.add_attachment(p.read_bytes(), maintype="application", subtype="pdf", filename=p.name)
    return msg, None


def _eml(msg, rid, why):
    OUTBOX.mkdir(parents=True, exist_ok=True)
    path = Path(OUTBOX) / f"{rid}.eml"
    path.write_bytes(bytes(msg))
    return {"where": "eml", "path": str(path), "why": why}


def save_draft(msg, rid, settings, imap=imaplib.IMAP4_SSL):
    """Put the message in Gmail Drafts; if Gmail isn't set up or refuses, write outbox/<id>.eml instead."""
    addr = (settings or {}).get("GMAIL_ADDRESS")
    pw = (settings or {}).get("GMAIL_APP_PASSWORD")
    if not addr or not pw:
        return _eml(msg, rid, "Gmail not set up")
    try:
        box = imap("imap.gmail.com", 993, timeout=30)
        try:
            box.login(addr, pw)
            typ, _ = box.append(DRAFTS, "\\Draft", None, bytes(msg))
            if typ != "OK":
                return _eml(msg, rid, "Gmail refused the draft")
        finally:
            try:
                box.logout()
            except Exception:
                pass
        return {"where": "gmail"}
    except imaplib.IMAP4.error:
        return _eml(msg, rid, "Gmail refused the login")
    except OSError:
        return _eml(msg, rid, "Couldn't reach Gmail")


# ---------------------------------------------------------------- store, rules, reach
import datetime as _dt  # noqa: E402

STORE = HERE / "recruiter.json"
_SUFFIXES = {"pvt", "private", "ltd", "limited", "llp", "inc", "llc", "technologies", "technology", "solutions",
             "india", "co", "company", "corp", "corporation", "the"}


def load_store(path=None):
    p = Path(path or STORE)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except ValueError:
        return {}


def save_store(d, path=None):
    p = Path(path or STORE)
    tmp = p.with_name(f"{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def norm_company(name):
    """'Kidsneuron Pvt. Ltd.' and 'KidsNeuron' -> 'kidsneuron'."""
    words = re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).split()
    return "".join(w for w in words if w not in _SUFFIXES) or "".join(words)


_LOCK = threading.RLock()        # one reach at a time may read-check-write the store
STALE_SEARCH = _dt.timedelta(minutes=15)


def _claimed(v):
    """Drafted, sent, or a search still running (a search older than 15 minutes is treated as dead)."""
    if v.get("status") in ("drafted", "approved", "sent", "referral asked"):
        return True
    if v.get("status") != "searching":
        return False
    try:
        return _dt.datetime.now() - _dt.datetime.fromisoformat(v.get("at")) < STALE_SEARCH
    except (TypeError, ValueError):
        return False


def already_emailed(store, company, rid):
    key = norm_company(company)
    return any(k != rid and _claimed(v) and norm_company(v.get("company")) == key for k, v in store.items())


def _settings():
    try:
        import linkedin_mail
        return linkedin_mail.settings() if linkedin_mail.configured() else None
    except Exception:
        return None


def _answers():
    p = HERE / "answers.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"answers": [], "wins": []}


def _resume(row, sheet=None, resumes=None):
    """The resume for this listing: the sheet's resume link (relative to the sheet's folder), else config's."""
    if sheet is None or resumes is None:
        try:
            from common import CFG
            sheet = CFG.get("sheet") if sheet is None else sheet
            resumes = CFG.get("resumes", {}) if resumes is None else resumes
        except Exception:
            resumes = resumes or {}
    link = row.get("resume")
    if link:
        p = Path(link.replace("\\", "/"))
        if not p.is_absolute() and sheet:
            p = Path(sheet).resolve().parent / p
        if p.is_file():
            return str(p)
    return (resumes or {}).get(row.get("sheet"))


def reach(row, *, find_fn=find, brief_fn=None, save_fn=save_draft, settings=None, answers=None, store_path=None):
    """Find an address and save a draft for one applied listing. Returns (and stores) the entry for that id."""
    rid = row["id"]
    e = {"company": row.get("company"), "role": row.get("role"), "email": None, "source": None, "confidence": None,
         "status": "none", "at": _dt.datetime.now().isoformat(timespec="seconds"), "why": None, "where": None,
         "path": None, "warn": None, "message_id": None}

    def done():   # re-read and merge, so searches that ran at the same time keep their entries
        with _LOCK:
            store = load_store(store_path)
            store[rid] = e
            save_store(store, store_path)
        return e

    with _LOCK:
        store = load_store(store_path)
        prev = store.get(rid)
        if prev and prev.get("status") in ("drafted", "sent"):
            return prev                       # this listing already has its email
        if not row.get("applied"):
            e["why"] = "not applied yet"
        elif row.get("caution"):
            e["why"] = "fee or caution flag"
        elif already_emailed(store, row.get("company"), rid):
            e["why"] = "already emailed this company"
        if e["why"]:
            store[rid] = e
            save_store(store, store_path)
            return e
        store[rid] = {**e, "status": "searching"}   # claims the company while the slow part runs
        save_store(store, store_path)
    try:
        return _search_and_draft(row, e, done, find_fn, brief_fn, save_fn, settings, answers)
    except Exception as ex:
        e.update(status="none", why=f"error ({type(ex).__name__})")
        done()
        raise


def _search_and_draft(row, e, done, find_fn, brief_fn, save_fn, settings, answers):
    rid = row["id"]
    if brief_fn is None:
        from brief import brief as brief_fn
    b = brief_fn(row) or {}
    if b.get("fee"):
        e["why"] = "fee or caution flag"
        return done()
    found = find_fn(row)
    if not found or not found.get("email"):
        e["why"] = (found or {}).get("why") or "no address on the posting or site"
        return done()
    e.update(email=found["email"], source=found.get("source"), confidence=found.get("confidence"), status="found")
    if found.get("confidence") == "low":
        e["why"] = "low confidence"
        return done()
    try:
        d = draft(row, b, answers if answers is not None else _answers())
    except ValueError as ex:
        e["why"] = str(ex)
        return done()
    settings = settings if settings is not None else _settings()
    msg, warn = build_message(d, found["email"], (settings or {}).get("GMAIL_ADDRESS"), _resume(row))
    res = save_fn(msg, rid, settings)
    e.update(status="drafted", where=res.get("where"), path=res.get("path"), message_id=msg["Message-ID"], subject=d["subject"],
             warn="; ".join(x for x in (warn, res.get("why")) if x) or None)
    return done()


def check_sent(store, settings, imap=imaplib.IMAP4_SSL):
    """Mark Gmail drafts as sent when their Message-ID shows up in Sent Mail. Returns how many changed."""
    todo = {k: v for k, v in store.items() if v.get("status") == "drafted" and v.get("where") == "gmail"
            and v.get("message_id")}
    if not todo or not settings or not settings.get("GMAIL_ADDRESS"):
        return 0
    changed = 0
    try:
        box = imap("imap.gmail.com", 993, timeout=30)
        try:
            box.login(settings["GMAIL_ADDRESS"], settings["GMAIL_APP_PASSWORD"])
            box.select(f'"{SENT}"' if " " in SENT else SENT, readonly=True)
            for v in todo.values():
                typ, data = box.search(None, "HEADER", "Message-ID", v["message_id"])
                if data and data[0] and data[0].strip():
                    v["status"], changed = "sent", changed + 1
        finally:
            try:
                box.logout()
            except Exception:
                pass
    except (imaplib.IMAP4.error, OSError):
        return changed
    return changed


def mark_sent(rid, store_path=None):
    store = load_store(store_path)
    if rid not in store:
        raise LookupError(f"No recruiter email recorded for '{rid}'.")
    store[rid]["status"] = "sent"
    save_store(store, store_path)
    return store[rid]


def describe(e):
    """One line for desk.py and the skill: where the address came from and what happened."""
    if e.get("status") == "referral asked":
        return f"Referral: asked {e.get('referrer')} on LinkedIn ({e.get('referrer_url')})"
    if not e.get("email"):
        return f"Recruiter: none ({e.get('why') or 'nothing found'})"
    src = domain_of(e.get("source") or "") or "posting"
    head = f"Recruiter: {e['email']} ({src}, {e.get('confidence')})"
    warn = f" [{e['warn']}]" if e.get("warn") else ""
    if e.get("status") == "sent":
        return head + " -> sent"
    if e.get("status") == "approved":
        return head + " -> approved, goes out at 9:00 IST"
    if e.get("status") == "drafted":
        return head + (" -> draft in Gmail" if e.get("where") == "gmail" else f" -> saved {e.get('path')}") + warn
    return head + f" -> not drafted ({e.get('why')})"


# ---------------------------------------------------------------- sending (only after Jitvan's OK)
import email as _email  # noqa: E402
import smtplib  # noqa: E402
from email.policy import default as _policy  # noqa: E402


def _find_draft(box, e):
    """uid of this entry's draft in Gmail Drafts: by Message-ID, else the newest draft to the same address and subject
    (Gmail can give an edited draft a new Message-ID)."""
    box.select(DRAFTS)
    uids = []
    if e.get("message_id"):
        typ, data = box.uid("SEARCH", None, "HEADER", "Message-ID", e["message_id"])
        uids = (data[0] or b"").split() if typ == "OK" and data else []
    if not uids and e.get("email") and e.get("subject"):
        q = lambda v: '"' + str(v).replace("\\", "").replace('"', '\\"') + '"'   # IMAP quoted strings
        typ, data = box.uid("SEARCH", None, "TO", q(e["email"]), "SUBJECT", q(e["subject"]))
        uids = (data[0] or b"").split() if typ == "OK" and data else []
    return uids[-1].decode() if uids and isinstance(uids[-1], bytes) else (uids[-1] if uids else None)


def _gmail(settings, imap):
    box = imap("imap.gmail.com", 993, timeout=30)
    box.login(settings["GMAIL_ADDRESS"], settings["GMAIL_APP_PASSWORD"].replace(" ", ""))
    return box


def _current(e, settings, imap):
    """(raw message, open IMAP box or None, uid or None) for the entry's draft as it is now."""
    if e.get("where") == "eml":
        return Path(e["path"]).read_bytes(), None, None
    box = _gmail(settings, imap)
    uid = _find_draft(box, e)
    if not uid:
        box.logout()
        raise LookupError("The draft isn't in Gmail Drafts any more (sent or deleted by hand?).")
    typ, data = box.uid("FETCH", uid, "(BODY.PEEK[])")
    raw = next((part[1] for part in (data or []) if isinstance(part, tuple)), None)
    if not raw:
        box.logout()
        raise LookupError("Couldn't read the draft from Gmail Drafts.")
    return raw, box, uid


def _entry(rid, store_path):
    e = load_store(store_path).get(rid)
    if not e:
        raise LookupError(f"No recruiter email recorded for '{rid}'.")
    if e.get("status") == "sent":
        raise ValueError(f"'{rid}' was already sent.")
    if e.get("status") not in ("drafted", "approved"):
        raise ValueError(f"'{rid}' has no draft to send ({e.get('status')}).")
    return e


def preview(rid, *, settings=None, store_path=None, imap=imaplib.IMAP4_SSL):
    """The draft exactly as it would go out: to, subject, body and attachment names. For showing Jitvan first."""
    settings = settings if settings is not None else _settings()
    e = _entry(rid, store_path)
    raw, box, _ = _current(e, settings or {}, imap)
    if box:
        box.logout()
    msg = _email.message_from_bytes(raw, policy=_policy)
    body = msg.get_body(preferencelist=("plain",))
    return {"to": msg["To"], "subject": msg["Subject"], "body": body.get_content() if body else "",
            "attachments": [a.get_filename() for a in msg.iter_attachments()]}


def send(rid, *, settings=None, store_path=None, imap=imaplib.IMAP4_SSL, smtp=smtplib.SMTP_SSL):
    """Send this listing's draft from the main Gmail account, then remove it from Drafts. Call only after Jitvan has
    seen the preview and said yes. Gmail keeps the sent copy in Sent Mail."""
    settings = settings if settings is not None else _settings()
    if not settings or not settings.get("GMAIL_ADDRESS"):
        raise RuntimeError("Gmail isn't set up (secrets.env).")
    with _LOCK:
        e = _entry(rid, store_path)
        raw, box, uid = _current(e, settings, imap)
        try:
            msg = _email.message_from_bytes(raw, policy=_policy)
            del msg["X-Unsent"]
            del msg["From"]
            msg["From"] = settings["GMAIL_ADDRESS"]
            try:
                s = smtp("smtp.gmail.com", 465, timeout=30)
                try:
                    s.login(settings["GMAIL_ADDRESS"], settings["GMAIL_APP_PASSWORD"].replace(" ", ""))
                    s.send_message(msg)
                finally:
                    try:
                        s.quit()
                    except Exception:
                        pass
            except smtplib.SMTPAuthenticationError:
                raise RuntimeError("Gmail refused the login") from None
            except (smtplib.SMTPException, OSError) as ex:
                raise RuntimeError(f"Couldn't send ({type(ex).__name__}); the draft is still in Drafts") from None
            if box and uid:
                try:
                    box.uid("STORE", uid, "+FLAGS", "(\\Deleted)")
                    box.expunge()
                except Exception:
                    pass
        finally:
            if box:
                try:
                    box.logout()
                except Exception:
                    pass
        store = load_store(store_path)
        store[rid].update(status="sent", sent_at=_dt.datetime.now().isoformat(timespec="seconds"),
                          message_id=msg["Message-ID"])
        save_store(store, store_path)
        return store[rid]


# ---------------------------------------------------------------- referral through an employee on LinkedIn
def _intro(answers):
    """'BSc Computer Science & Statistics student at CHRIST, Bengaluru' from the education answer."""
    edu = (_answer(answers, "education") or "").split(". ")[0].strip(" .")
    degree, _, school = edu.partition(", ")
    school = re.sub(r"\s*\([^)]*\)", "", school).strip()
    return (f"{degree} student at {school}" if school else f"{degree} student").strip() if degree else "student"


def referral_note(row, answers, first_name):
    """Connection-request note, at most 200 characters (LinkedIn's limit for free accounts)."""
    name = (_answer(answers, "name") or "").split(" ")[0] or "a student"
    role, company = _clean(row.get("role")) or "internship", display_company(_clean(row.get("company")))
    intro = _intro(answers)
    school = intro.split(" at ", 1)[1] if " at " in intro else ""
    for who in (f"I'm {name}, a {intro}.", f"I'm {name}, a student at {school}." if school else "",
                f"I'm {name}, a {intro.split(' at ')[0]}.", f"I'm {name}."):
        if not who:
            continue
        n = (f"Hi {first_name}, {who} I've applied for the {role} role at {company}. "
             f"Would you be open to referring me? Thank you.")
        if len(n) <= 200:
            return n
    return n[:197].rstrip() + "..."


def referral_message(row, brief, answers, first_name):
    """Follow-up once they accept: a short note with two matching wins. The resume goes as an attachment."""
    name = _answer(answers, "name") or ""
    role, company = _clean(row.get("role")) or "internship", display_company(_clean(row.get("company")))
    wins = [w for _, w in match_wins(brief or {}, (answers or {}).get("wins") or [], 2)]
    lines = [_clause(w) for w in wins]
    did = " ".join(f"I {c[0].lower()}{c[1:]}." for c in lines if c)
    body = (f"Hi {first_name},\n\nThank you for connecting. I've applied for the {role} role at {company}. "
            f"I am a {_intro(answers)}. {did}\n\nI've attached my resume. If you think I'd be a fit, a referral "
            f"would mean a lot to me, and I'd be happy to answer anything about my work.\n\nThanks,\n{name}")
    return {"subject": f"Referral for {role} at {company}", "body": re.sub(r" {2,}", " ", body)}


def log_referral(row, referrer, url, store_path=None):
    """Record that an employee was asked for a referral (counts as this company's one outreach)."""
    with _LOCK:
        store = load_store(store_path)
        e = store.get(row["id"], {})
        e.update(company=row.get("company"), role=row.get("role"), status="referral asked", referrer=referrer,
                 referrer_url=url, at=_dt.datetime.now().isoformat(timespec="seconds"))
        store[row["id"]] = e
        save_store(store, store_path)
        return e


# ---------------------------------------------------------------- approve now, send at 9:00 IST
def approve(rid, store_path=None):
    """Jitvan has read this draft and said yes: queue it for the next 9:00 IST send."""
    with _LOCK:
        store = load_store(store_path)
        e = store.get(rid)
        if not e or e.get("status") != "drafted":
            raise ValueError(f"'{rid}' has no draft waiting ({(e or {}).get('status')}).")
        e.update(status="approved", approved_at=_dt.datetime.now().isoformat(timespec="seconds"))
        save_store(store, store_path)
        return e


def send_approved(*, settings=None, store_path=None, imap=imaplib.IMAP4_SSL, smtp=smtplib.SMTP_SSL):
    """Send every approved draft (the 9:00 IST run). One failure doesn't stop the rest; it stays approved."""
    out = []
    for rid, e in load_store(store_path).items():
        if e.get("status") != "approved":
            continue
        try:
            send(rid, settings=settings, store_path=store_path, imap=imap, smtp=smtp)
            out.append({"id": rid, "company": e.get("company"), "to": e.get("email"), "ok": True})
        except Exception as ex:
            out.append({"id": rid, "company": e.get("company"), "to": e.get("email"), "ok": False,
                        "why": f"{type(ex).__name__}: {ex}"})
    return out
