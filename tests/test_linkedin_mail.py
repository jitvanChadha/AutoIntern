import linkedin_mail as lm


def _secrets(tmp_path, monkeypatch, text):
    p = tmp_path / "secrets.env"
    p.write_text(text, encoding="utf-8")
    monkeypatch.setattr(lm, "SECRETS", p)


def test_alerts_use_their_own_account_when_set(tmp_path, monkeypatch):
    _secrets(tmp_path, monkeypatch, "GMAIL_ADDRESS=main@gmail.com\nGMAIL_APP_PASSWORD=aaaa bbbb\n"
                                    "LINKEDIN_GMAIL_ADDRESS=alerts@gmail.com\nLINKEDIN_GMAIL_APP_PASSWORD=cccc dddd\n")
    assert lm.alerts_login() == ("alerts@gmail.com", "ccccdddd")
    assert lm.alerts_configured() and lm.configured()


def test_alerts_fall_back_to_the_main_account(tmp_path, monkeypatch):
    _secrets(tmp_path, monkeypatch, "GMAIL_ADDRESS=main@gmail.com\nGMAIL_APP_PASSWORD=aaaa bbbb\n")
    assert lm.alerts_login() == ("main@gmail.com", "aaaabbbb")


def test_alerts_account_without_password_is_not_configured(tmp_path, monkeypatch):
    _secrets(tmp_path, monkeypatch, "GMAIL_ADDRESS=main@gmail.com\nGMAIL_APP_PASSWORD=aaaa\n"
                                    "LINKEDIN_GMAIL_ADDRESS=alerts@gmail.com\nLINKEDIN_GMAIL_APP_PASSWORD=\n")
    assert lm.alerts_login() is None and not lm.alerts_configured()
    assert lm.configured()            # drafts still work with the main account


def test_internships_logs_in_to_the_alerts_account(tmp_path, monkeypatch):
    _secrets(tmp_path, monkeypatch, "GMAIL_ADDRESS=main@gmail.com\nGMAIL_APP_PASSWORD=a\n"
                                    "LINKEDIN_GMAIL_ADDRESS=alerts@gmail.com\nLINKEDIN_GMAIL_APP_PASSWORD=c\n")
    seen = []

    class Box:
        def __init__(self, *a, **kw): pass
        def login(self, a, p): seen.append(a)
        def select(self, *a, **kw): return ("OK", [b"0"])
        def search(self, *a): return ("OK", [b""])
        def logout(self): pass
    monkeypatch.setattr(lm.imaplib, "IMAP4_SSL", Box)
    assert lm.internships() == [] and seen == ["alerts@gmail.com"]
