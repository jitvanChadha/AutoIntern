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
