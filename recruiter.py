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
