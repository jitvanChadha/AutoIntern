import recruiter as rc


# ---------------------------------------------------------------- Task 1: extract, filter, rank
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


# ---------------------------------------------------------------- Task 2: fetch and find
PAGES = {
    "https://internshala.com/internship/detail/x1": '<div>About Acme</div><a href="https://www.acme.in">Website</a>',
    "https://www.acme.in/": '<a href="/careers">Careers</a><a href="https://twitter.com/acme">t</a> info@acme.in',
    "https://www.acme.in/careers": 'Write to careers@acme.in',
}


def fake(url, polite=True):
    return PAGES.get(url)


def test_find_walks_posting_then_site():
    row = {"id": "x1", "company": "Acme", "link": "https://internshala.com/internship/detail/x1"}
    assert rc.find(row, fetch=fake) == {"email": "careers@acme.in", "source": "https://www.acme.in/careers",
                                        "confidence": "high"}


def test_find_uses_address_printed_in_posting_first():
    pages = dict(PAGES)
    pages["https://internshala.com/internship/detail/x1"] += " Send CVs to priya@acme.in"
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
        def parse(self, lines): pass
        def can_fetch(self, ua, u): return False
    monkeypatch.setattr(rc.urllib.robotparser, "RobotFileParser", RP)
    monkeypatch.setattr(rc, "_get", lambda url, limit: (200, "User-agent: *\nDisallow: /"))
    rc._ROBOTS.clear()
    assert rc.fetch_html("https://blocked.example.org/", polite=False) is None


# ---------------------------------------------------------------- Task 3: wins and the draft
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


# ---------------------------------------------------------------- Task 4: save the draft
import imaplib  # noqa: E402
from email import message_from_bytes  # noqa: E402

D = {"subject": "S", "body": "Hello"}


def test_build_message_attaches_pdf(tmp_path):
    pdf = tmp_path / "cv.pdf"
    pdf.write_bytes(b"%PDF-1.4 x")
    msg, warn = rc.build_message(D, "hr@acme.in", "me@gmail.com", str(pdf))
    assert warn is None and msg["To"] == "hr@acme.in" and msg["Message-ID"]
    assert [p.get_filename() for p in msg.iter_attachments()] == ["cv.pdf"]


def test_missing_resume_still_drafts(tmp_path):
    msg, warn = rc.build_message(D, "hr@acme.in", None, str(tmp_path / "gone.pdf"))
    assert warn == "resume not attached" and list(msg.iter_attachments()) == []


class FakeImap:
    calls = []
    def __init__(self, host, port, **kw): FakeImap.calls.append(("init", kw))
    def login(self, a, p): FakeImap.calls.append(("login", a))
    def append(self, box, flags, when, data):
        FakeImap.calls.append(("append", box, flags))
        return ("OK", [b""])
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


# ---------------------------------------------------------------- Task 5: store, rules, reach
def _row(**kw):
    r = {"id": "a1", "company": "KidsNeuron", "role": "Web Developer Intern", "sheet": "Software Developer",
         "source": "Internshala", "applied": True, "caution": None,
         "link": "https://internshala.com/internship/detail/a1"}
    r.update(kw)
    return r


def FOUND(row):
    return {"email": "hr@kidsneuron.com", "source": "https://kidsneuron.com/careers", "confidence": "high"}


def BRIEF_OK(row):
    return {"work": ["React"], "skills_asked": ["React"], "fee": False}


def SAVED(msg, rid, settings):
    return {"where": "gmail"}


def test_norm_company_variants():
    assert rc.norm_company("KidsNeuron") == rc.norm_company("Kidsneuron Pvt. Ltd.") == "kidsneuron"


def test_reach_drafts_and_records(tmp_path):
    e = rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=tmp_path / "r.json")
    assert e["status"] == "drafted" and e["email"] == "hr@kidsneuron.com" and e["where"] == "gmail"
    assert rc.load_store(tmp_path / "r.json")["a1"]["status"] == "drafted"


def test_one_email_per_company(tmp_path):
    p = tmp_path / "r.json"
    rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    e = rc.reach(_row(id="a2", company="Kidsneuron Pvt Ltd"), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED,
                 answers=ANS, store_path=p)
    assert e["status"] == "none" and e["why"] == "already emailed this company"


def test_rules_block(tmp_path):
    p = tmp_path / "r.json"
    kw = dict(find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    assert rc.reach(_row(applied=False), **kw)["why"] == "not applied yet"
    assert rc.reach(_row(caution="FEE"), **kw)["why"] == "fee or caution flag"

    def low(row):
        return {"email": "support@x.in", "source": "s", "confidence": "low"}
    e = rc.reach(_row(id="b1", company="X"), **{**kw, "find_fn": low})
    assert (e["status"], e["why"]) == ("found", "low confidence")


def test_check_sent_marks_hits():
    class Box:
        def __init__(self, *a, **kw): pass
        def login(self, *a): pass
        def select(self, box, readonly=False): return ("OK", [b"1"])
        def search(self, charset, *crit): return ("OK", [b"7"] if crit[-1] == "<m1@autointern.local>" else [b""])
        def logout(self): pass
    store = {"a1": {"status": "drafted", "where": "gmail", "message_id": "<m1@autointern.local>"},
             "a2": {"status": "drafted", "where": "gmail", "message_id": "<m2@autointern.local>"}}
    assert rc.check_sent(store, {"GMAIL_ADDRESS": "a", "GMAIL_APP_PASSWORD": "b"}, imap=Box) == 1
    assert store["a1"]["status"] == "sent" and store["a2"]["status"] == "drafted"


# ---------------------------------------------------------------- found in the hands-on check
def test_greeting_drops_legal_suffix():
    for name in ("Finflock Systems Private Limited", "Finflock Systems Pvt. Ltd.", "Finflock Systems LLP"):
        assert rc.draft({**ROW, "company": name}, BRIEF, ANS)["body"].startswith("Dear Finflock Systems team,")


def test_resume_link_relative_to_sheet(tmp_path):
    (tmp_path / "Resumes").mkdir()
    pdf = tmp_path / "Resumes" / "cv.pdf"
    pdf.write_bytes(b"%PDF")
    row = {"resume": "Resumes\\cv.pdf", "sheet": "Software Developer"}
    assert rc._resume(row, sheet=str(tmp_path / "Internships.xlsx"), resumes={}) == str(pdf)
    gone = {"resume": "Resumes\\gone.pdf", "sheet": "Software Developer"}
    assert rc._resume(gone, sheet=str(tmp_path / "Internships.xlsx"), resumes={"Software Developer": str(pdf)}) == str(pdf)


# ---------------------------------------------------------------- final review fixes
def test_append_refused_falls_back_to_eml(tmp_path, monkeypatch):
    class No(FakeImap):
        def append(self, box, flags, when, data): return ("NO", [b"[TRYCREATE] no such mailbox"])
    monkeypatch.setattr(rc, "OUTBOX", tmp_path)
    msg, _ = rc.build_message(D, "hr@acme.in", "me@gmail.com", None)
    got = rc.save_draft(msg, "x3", {"GMAIL_ADDRESS": "me@gmail.com", "GMAIL_APP_PASSWORD": "p"}, imap=No)
    assert got["where"] == "eml" and got["why"] == "Gmail refused the draft" and (tmp_path / "x3.eml").exists()


def test_imap_has_a_timeout():
    FakeImap.calls.clear()
    msg, _ = rc.build_message(D, "hr@acme.in", "me@gmail.com", None)
    rc.save_draft(msg, "x1", {"GMAIL_ADDRESS": "me@gmail.com", "GMAIL_APP_PASSWORD": "p"}, imap=FakeImap)
    assert ("init", {"timeout": 30}) in FakeImap.calls


def test_overlapping_reaches_keep_both_entries_and_one_per_company(tmp_path):
    p = tmp_path / "r.json"
    kw = dict(brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    inner = {}

    def slow_find(row):   # while a1 is searching, two other searches run and finish
        inner["a2"] = rc.reach(_row(id="a2", company="Kidsneuron Pvt Ltd"), find_fn=FOUND, **kw)
        inner["b1"] = rc.reach(_row(id="b1", company="Other Co"), find_fn=FOUND, **kw)
        return FOUND(row)
    rc.reach(_row(), find_fn=slow_find, **kw)
    store = rc.load_store(p)
    assert inner["a2"]["why"] == "already emailed this company"
    assert store["a1"]["status"] == "drafted" and store["b1"]["status"] == "drafted"


def test_stale_search_claim_expires(tmp_path):
    p = tmp_path / "r.json"
    rc.save_store({"old": {"company": "KidsNeuron", "status": "searching", "at": "2026-01-01T00:00:00"}}, p)
    e = rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=SAVED, answers=ANS, store_path=p)
    assert e["status"] == "drafted"


def test_same_listing_is_not_drafted_twice(tmp_path):
    p, saves = tmp_path / "r.json", []

    def save(msg, rid, settings):
        saves.append(rid)
        return {"where": "gmail"}
    first = rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=save, answers=ANS, store_path=p)
    again = rc.reach(_row(), find_fn=FOUND, brief_fn=BRIEF_OK, save_fn=save, answers=ANS, store_path=p)
    assert saves == ["a1"] and again["message_id"] == first["message_id"] and again["status"] == "drafted"


def test_dirty_posting_text_keeps_the_body_clean():
    brief = {"work": ["Acme | Backend Engineer | Python, Django | Remote | https://acme.io/jobs"], "skills_asked": []}
    row = {"company": "Acme: Labs!", "role": "Backend Engineer — Python: Intern", "source": "Hacker News"}
    body = rc.draft(row, brief, ANS)["body"]
    assert not any(ch in body for ch in "—–;:!|") and "http" not in body
    assert "Your posting mentions Acme" not in body


def test_address_printed_in_posting_kept_even_on_another_domain():
    pages = {"https://internshala.com/internship/detail/s1":
             '<div>About SK</div><a href="https://saikrishnaenterprises.in">Website</a> Mail hrsk@gmail.com',
             "https://saikrishnaenterprises.in/": "info@saikrishnaenterprises.in"}
    row = {"id": "s1", "company": "SK", "link": "https://internshala.com/internship/detail/s1"}
    got = rc.find(row, fetch=lambda u, polite=True: pages.get(u))
    assert got["email"] == "hrsk@gmail.com" and got["confidence"] == "high"


def test_application_form_hosts_are_not_the_company_site():
    row = {"id": "w1", "company": "Acme", "link": "https://apply.workable.com/acme/j/123/"}
    got = rc.find(row, fetch=lambda u, polite=True: "Questions? hello@workable.com" if "workable" in u else None)
    assert got["email"] is None


def test_extract_percent_encoded_mailto_and_entities():
    html = '<a href="mailto:%20jobs@acme.in">x</a> hr&#64;acme.in'
    assert rc.extract_emails(html) == ["jobs@acme.in", "hr@acme.in"]


def test_customer_service_addresses_are_low_confidence():
    for e in ("services@cleartax.in", "care@acme.in", "customercare@acme.in", "customer.service@acme.in", "feedback@acme.in"):
        assert rc.rank(e)[0] == "low", e
    assert rc.rank("careers@acme.in")[0] == "high"


def test_placeholder_addresses_from_page_templates_are_never_used():
    for e in ("you@company.com", "name@company.com", "your.name@example.com", "john.doe@yourcompany.com", "email@domain.com"):
        assert not rc.usable(e, None, True), e
    assert rc.usable("priya.sharma@acme.in", "acme.in", True)
