"""Recruiter email: find a public company address (free sources only), draft a short note from the user's real wins,
and save it to Gmail Drafts or an .eml file. AutoIntern never sends anything.

Used by desk.py (`mark <id> applied`, `reach`) and the dashboard. See docs/superpowers/specs/2026-12-20-recruiter-email-design.md.
"""
import re
from urllib.parse import urlparse

PLATFORM_DOMAINS = ("internshala.com", "linkedin.com", "greenhouse.io", "lever.co", "ashbyhq.com", "wellfound.com",
                    "angel.co", "ycombinator.com", "workatastartup.com", "google.com", "gstatic.com", "sentry.io",
                    "sentry-next.wixpress.com", "wixpress.com", "wix.com", "example.com", "example.org", "domain.com",
                    "email.com", "yourdomain.com", "cloudflare.com", "w3.org", "schema.org", "facebook.com",
                    "twitter.com", "instagram.com", "naukri.com", "indeed.com", "glassdoor.com", "hn.algolia.com")
HIRING = ("hr", "careers", "career", "jobs", "job", "recruit", "talent", "hiring", "people")
GENERAL = ("hello", "contact", "info", "team", "office", "admin", "mail", "enquiry", "enquiries", "inquiry", "connect")
LOW = ("support", "sales", "billing", "help", "marketing", "press", "media", "privacy", "legal", "abuse", "webmaster")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".css", ".js")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_AT = re.compile(r"\s*[\[\(\{]\s*at\s*[\]\)\}]\s*", re.I)
_DOT = re.compile(r"\s*[\[\(\{]\s*dot\s*[\]\)\}]\s*", re.I)
_NOREPLY = re.compile(r"^(no-?reply|do-?not-?reply|mailer-daemon|bounce)", re.I)


# ---------------------------------------------------------------- extract, filter, rank
def extract_emails(html):
    """Addresses in page order: mailto links, plain text, and 'hr [at] acme [dot] in' forms. Lowercase, no repeats."""
    text = _DOT.sub(".", _AT.sub("@", html or ""))
    out = []
    for m in _EMAIL.finditer(text):
        e = m.group(0).strip(".").lower()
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


def _same_site(dom, site):
    return dom == site or dom.endswith("." + site) or site.endswith("." + dom)


def usable(email, site_domain, on_company_site):
    """No job boards or platforms, no no-reply boxes; another domain only if the company's own site lists it."""
    local, _, dom = email.partition("@")
    if any(dom == p or dom.endswith("." + p) for p in PLATFORM_DOMAINS):
        return False
    if _NOREPLY.match(local):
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
    d = domain_of(url)
    return any(d == b or d.endswith("." + b) for b in JOB_BOARDS)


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
    on_site = bool(link) and not _is_board(link)
    cands = [(e, link) for e in extract_emails(posting) if usable(e, site_dom, on_site)]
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
