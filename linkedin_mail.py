"""LinkedIn postings from LinkedIn's own job alert emails (no crawling of linkedin.com).

You set up job alerts on LinkedIn; LinkedIn emails new postings to your Gmail; this reads those emails
(read-only: nothing is marked read, moved or deleted) and hands the internships to refresh.py.

Setup (once):
  1. On LinkedIn, search e.g. "cybersecurity intern" in Bengaluru / Remote and switch on "Set alert" (daily).
  2. In your Google account turn on 2-Step Verification, then create an app password at
     https://myaccount.google.com/apppasswords
  3. Copy secrets.example.env to secrets.env (same folder) and fill in your Gmail address and that app password.
     If LinkedIn emails a different Gmail account, also fill in LINKEDIN_GMAIL_ADDRESS and an app password for that
     account; the alerts are read from there and everything else keeps using the main account.

  python linkedin_mail.py        -> shows what it finds in the last few days
"""
import datetime as dt
import email
import email.utils
import html as H
import imaplib
import re
import sys
from email.header import decode_header
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECRETS = HERE / "secrets.env"
SENDERS = ["jobalerts-noreply@linkedin.com", "jobs-noreply@linkedin.com", "jobs-listings@linkedin.com"]
INTERN = re.compile(r"\bintern(s|ship|ships)?\b|trainee|apprentice", re.I)
PLACE_OK = re.compile(r"bengaluru|bangalore|karnataka|\bindia\b|remote", re.I)


def settings():
    """Reads secrets.env (KEY=value lines). The password never leaves this machine."""
    if not SECRETS.exists():
        return {}
    out = {}
    for line in SECRETS.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def configured():
    """The main Gmail account (recruiter-email drafts, and LinkedIn alerts unless they have their own account)."""
    s = settings()
    return bool(s.get("GMAIL_ADDRESS") and s.get("GMAIL_APP_PASSWORD"))


def alerts_login():
    """(address, app password) of the inbox LinkedIn's alerts arrive in: LINKEDIN_GMAIL_* if set, else GMAIL_*."""
    s = settings()
    if s.get("LINKEDIN_GMAIL_ADDRESS"):
        addr, pw = s["LINKEDIN_GMAIL_ADDRESS"], s.get("LINKEDIN_GMAIL_APP_PASSWORD", "")
    else:
        addr, pw = s.get("GMAIL_ADDRESS", ""), s.get("GMAIL_APP_PASSWORD", "")
    return (addr, pw.replace(" ", "")) if addr and pw else None


def alerts_configured():
    return alerts_login() is not None


def _subject(msg):
    parts = decode_header(msg.get("Subject", ""))
    return "".join(p.decode(enc or "utf-8", "ignore") if isinstance(p, bytes) else p for p, enc in parts)


def _html(msg):
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "ignore")
    for part in msg.walk():
        if part.get_content_type() == "text/plain":
            return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "ignore")
    return ""


def _clean(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", H.unescape(s)).strip()


def parse_alert(body, received):
    """Job cards in one alert email -> listings. Each card links to /jobs/view/<id>; the link text is the title and
    the text right after it holds company and location (LinkedIn writes them as 'Company · Location')."""
    out, seen = [], set()
    is_html = "<a" in body.lower()
    if is_html:
        anchors = list(re.finditer(r'<a[^>]+href="([^"]*linkedin\.com/(?:comm/)?jobs/view/(\d+)[^"]*)"[^>]*>(.*?)</a>', body, re.I | re.S))
    else:
        anchors = []
    for i, m in enumerate(anchors):
        job_id, title = m.group(2), _clean(m.group(3))
        if job_id in seen or not title or len(title) > 150 or title.lower() in ("view job", "apply", "see all jobs"):
            continue
        end = anchors[i + 1].start() if i + 1 < len(anchors) else m.end() + 1500
        raw = body[m.end():end]
        after = _clean(raw)[:300]
        lines = [x for x in (_clean(c) for c in re.split(r"<(?:/p|br|/td|/tr|/div|/li|/h\d)\b[^>]*>", raw)) if x]
        bits = [b.strip() for line in lines[:3] for b in re.split(r"\s+[·•|]\s+", line) if b.strip()]
        company = bits[0] if bits else ""
        location = next((b for b in bits[1:4] if PLACE_OK.search(b) or "," in b), bits[1] if len(bits) > 1 else "")
        seen.add(job_id)
        out.append({"title": title, "company": company[:80], "location": location[:80], "id": job_id, "context": after})
    if not is_html:  # plain-text alerts: "Title\nCompany\nLocation\nView job: https://www.linkedin.com/comm/jobs/view/123..."
        for m in re.finditer(r"((?:[^\n]+\n){1,4})[^\n]*https?://www\.linkedin\.com/(?:comm/)?jobs/view/(\d+)", body):
            lines = [l.strip() for l in m.group(1).splitlines() if l.strip()]
            if m.group(2) in seen or not lines:
                continue
            seen.add(m.group(2))
            title = lines[0]
            out.append({"title": title, "company": lines[1] if len(lines) > 1 else "", "location": lines[2] if len(lines) > 2 else "",
                        "id": m.group(2), "context": " ".join(lines)})
    for j in out:
        j.update(url=f"https://www.linkedin.com/jobs/view/{j['id']}/", stipend="Not stated - confirm", min=None, max=None,
                 source="LinkedIn (job alert email)", skills=j["context"], posted_on=received)
    return out


def internships(days=3):
    """Intern listings in Bangalore / India / remote from LinkedIn alert emails received in the last `days` days."""
    login = alerts_login()
    if not login:
        return []
    box = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=60)
    try:
        box.login(*login)
        box.select("INBOX", readonly=True)  # read-only: nothing gets marked as read
        since = (dt.date.today() - dt.timedelta(days=days)).strftime("%d-%b-%Y")
        ids = set()
        for sender in SENDERS:
            typ, data = box.search(None, "FROM", f'"{sender}"', "SINCE", since)
            if typ == "OK" and data and data[0]:
                ids.update(data[0].split())
        out, seen = [], set()
        for i in sorted(ids):
            typ, data = box.fetch(i, "(BODY.PEEK[])")
            if typ != "OK" or not data or not isinstance(data[0], tuple):
                continue
            msg = email.message_from_bytes(data[0][1])
            try:
                received = email.utils.parsedate_to_datetime(msg.get("Date")).date()
            except (TypeError, ValueError):
                received = dt.date.today()
            for j in parse_alert(_html(msg), received):
                if j["url"] in seen:
                    continue
                seen.add(j["url"])
                if INTERN.search(j["title"]) and (PLACE_OK.search(j["location"] + " " + j["context"])):
                    out.append(j)
        return out
    finally:
        try:
            box.logout()
        except Exception:
            pass


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if not configured():
        print("Not set up yet: create secrets.env (see the top of this file).")
        sys.exit(0)
    sys.path.insert(0, str(HERE))
    from common import classify
    jobs = internships(days=int(sys.argv[1]) if len(sys.argv) > 1 else 7)
    print(f"{len(jobs)} internships in LinkedIn alert emails")
    for j in jobs:
        print(f"- [{classify(j['title'], j['skills']) or 'no sheet'}] {j['company']} | {j['title']} | {j['location']} | {j['posted_on']} | {j['url']}")
