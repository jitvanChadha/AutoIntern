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
