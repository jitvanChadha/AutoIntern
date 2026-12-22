import email
from email.policy import default

import pytest

import recruiter as rc

SET = {"GMAIL_ADDRESS": "me@gmail.com", "GMAIL_APP_PASSWORD": "pw"}


def _raw(mid="<m1@autointern.local>", to="hr@acme.in", subject="Application for Intern, Me"):
    msg, _ = rc.build_message({"subject": subject, "body": "Hello"}, to, "me@gmail.com", None)
    msg.replace_header("Message-ID", mid)
    return bytes(msg)


class Box:
    """A Gmail Drafts folder holding {uid: raw}."""
    drafts, log = {}, []

    def __init__(self, *a, **kw): pass
    def login(self, a, p): Box.log.append(("login", a))
    def select(self, name, readonly=False): Box.log.append(("select", name)); return ("OK", [b"1"])

    def uid(self, cmd, *args):
        Box.log.append((cmd,) + args)
        if cmd == "SEARCH" and any(" " in str(x) and not str(x).startswith('"') for x in args[1:] if x):
            return ("BAD", [b"Could not parse command"])    # Gmail rejects unquoted search values with spaces
        unq = lambda x: x[1:-1].replace('\\"', '"') if isinstance(x, str) and x.startswith('"') else x
        args = tuple(unq(x) for x in args)
        if cmd == "SEARCH":
            if args[1] == "HEADER":
                hits = [u for u, r in Box.drafts.items() if args[3] in r.decode()]
            else:   # TO x SUBJECT y
                hits = [u for u, r in Box.drafts.items() if args[2] in r.decode() and args[4] in r.decode()]
            return ("OK", [" ".join(hits).encode()])
        if cmd == "FETCH":
            return ("OK", [(b"1 (BODY[] {n}", Box.drafts[args[0]])])
        if cmd == "STORE":
            Box.drafts.pop(args[0], None); return ("OK", [b""])
        return ("OK", [b""])

    def expunge(self): Box.log.append(("expunge",))
    def logout(self): pass


class Smtp:
    sent = []

    def __init__(self, host, port, timeout=None): pass
    def login(self, a, p): pass
    def send_message(self, msg): Smtp.sent.append(msg)
    def quit(self): pass


@pytest.fixture(autouse=True)
def _reset():
    Box.drafts, Box.log, Smtp.sent = {}, [], []


def _store(tmp_path, **kw):
    p = tmp_path / "r.json"
    e = {"company": "Acme", "role": "Intern", "email": "hr@acme.in", "status": "drafted", "where": "gmail",
         "message_id": "<m1@autointern.local>", "subject": "Application for Intern, Me"}
    e.update(kw)
    rc.save_store({"a1": e}, p)
    return p


def test_send_gmail_draft_sends_it_and_removes_the_draft(tmp_path):
    p = _store(tmp_path)
    Box.drafts = {"7": _raw()}
    e = rc.send("a1", settings=SET, store_path=p, imap=Box, smtp=Smtp)
    assert len(Smtp.sent) == 1 and Smtp.sent[0]["To"] == "hr@acme.in" and "X-Unsent" not in Smtp.sent[0]
    assert Smtp.sent[0]["From"] == "me@gmail.com"
    assert Box.drafts == {} and ("expunge",) in Box.log
    assert e["status"] == "sent" and rc.load_store(p)["a1"]["status"] == "sent" and e.get("sent_at")


def test_send_finds_a_draft_you_edited_by_address_and_subject(tmp_path):
    p = _store(tmp_path)
    Box.drafts = {"9": _raw(mid="<edited@mail.gmail.com>")}
    rc.send("a1", settings=SET, store_path=p, imap=Box, smtp=Smtp)
    assert len(Smtp.sent) == 1 and Box.drafts == {}


def test_send_refuses_when_the_draft_is_gone(tmp_path):
    p = _store(tmp_path)
    with pytest.raises(LookupError, match="Drafts"):
        rc.send("a1", settings=SET, store_path=p, imap=Box, smtp=Smtp)
    assert Smtp.sent == [] and rc.load_store(p)["a1"]["status"] == "drafted"


def test_send_refuses_twice(tmp_path):
    p = _store(tmp_path, status="sent")
    with pytest.raises(ValueError, match="already sent"):
        rc.send("a1", settings=SET, store_path=p, imap=Box, smtp=Smtp)


def test_send_eml_file(tmp_path):
    f = tmp_path / "a1.eml"
    f.write_bytes(_raw())
    p = _store(tmp_path, where="eml", path=str(f))
    rc.send("a1", settings=SET, store_path=p, imap=Box, smtp=Smtp)
    assert len(Smtp.sent) == 1 and rc.load_store(p)["a1"]["status"] == "sent"


def test_preview_reads_the_current_draft(tmp_path):
    p = _store(tmp_path)
    Box.drafts = {"7": _raw()}
    v = rc.preview("a1", settings=SET, store_path=p, imap=Box)
    assert v["to"] == "hr@acme.in" and v["subject"].startswith("Application") and "Hello" in v["body"]
    assert v["attachments"] == []


ANS = {"answers": [{"key": "name", "answer": "Jitvan Chadha"},
                   {"key": "education", "answer": "B.Sc. Computer Science & Statistics, CHRIST (Deemed to be University), Bengaluru"}],
       "wins": [{"line": "Built a website for a client", "tags": ["react"]}]}


def test_referral_note_fits_linkedin_and_names_the_role():
    row = {"company": "Acme Technologies Pvt Ltd", "role": "Software Developer Intern"}
    n = rc.referral_note(row, ANS, "Priya")
    assert len(n) <= 200 and n.startswith("Hi Priya") and "Software Developer Intern" in n and "Acme" in n
    assert "Pvt" not in n and not any(ch in n for ch in "—;!")


def test_referral_message_mentions_resume_and_a_win():
    row = {"company": "Acme", "role": "Software Developer Intern"}
    m = rc.referral_message(row, {"skills_asked": ["React"]}, ANS, "Priya")
    assert m["body"].startswith("Hi Priya") and "resume" in m["body"].lower() and "website" in m["body"]


def test_log_referral_claims_the_company(tmp_path):
    p = tmp_path / "r.json"
    e = rc.log_referral({"id": "b1", "company": "Acme Pvt Ltd", "role": "Intern"}, "Priya Rao",
                        "https://www.linkedin.com/in/priya", store_path=p)
    assert e["status"] == "referral asked" and e["referrer"] == "Priya Rao"
    assert rc.already_emailed(rc.load_store(p), "Acme", "b2")
    assert "referral" in rc.describe(e).lower()


def test_approve_queues_and_send_approved_sends_only_approved(tmp_path):
    p = tmp_path / "r.json"
    base = {"company": "Acme", "role": "Intern", "email": "hr@acme.in", "where": "gmail",
            "message_id": "<m1@autointern.local>", "subject": "Application for Intern, Me"}
    rc.save_store({"a1": {**base, "status": "drafted"},
                   "b1": {**base, "company": "Beta", "email": "hr@beta.in", "status": "drafted",
                          "message_id": "<m2@autointern.local>"}}, p)
    e = rc.approve("a1", store_path=p)
    assert e["status"] == "approved" and "9:00" in rc.describe(e)
    assert rc.already_emailed(rc.load_store(p), "Acme", "zz")
    Box.drafts = {"7": _raw(), "8": _raw(mid="<m2@autointern.local>", to="hr@beta.in")}
    done = rc.send_approved(settings=SET, store_path=p, imap=Box, smtp=Smtp)
    assert [r["id"] for r in done] == ["a1"] and done[0]["ok"]
    st = rc.load_store(p)
    assert st["a1"]["status"] == "sent" and st["b1"]["status"] == "drafted" and len(Smtp.sent) == 1


def test_approve_needs_a_draft(tmp_path):
    p = _store(tmp_path, status="sent")
    with pytest.raises(ValueError):
        rc.approve("a1", store_path=p)


def test_send_approved_keeps_going_when_one_fails(tmp_path):
    p = tmp_path / "r.json"
    base = {"company": "Acme", "role": "Intern", "email": "hr@acme.in", "where": "gmail", "status": "approved",
            "subject": "Application for Intern, Me"}
    rc.save_store({"gone": {**base, "message_id": "<x@y>", "email": "nobody@x.in"},
                   "a1": {**base, "message_id": "<m1@autointern.local>"}}, p)
    Box.drafts = {"7": _raw()}
    done = rc.send_approved(settings=SET, store_path=p, imap=Box, smtp=Smtp)
    assert {r["id"]: r["ok"] for r in done} == {"gone": False, "a1": True}
    assert rc.load_store(p)["gone"]["status"] == "approved"
