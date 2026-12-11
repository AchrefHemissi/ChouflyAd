"""Forgot password (#21): a link by email, only for real accounts, that works once, expires, and logs out the rest."""
import time

import pytest
from fastapi.testclient import TestClient

from app.infrastructure import config, mailer
from app.main import app
from app.services import accounts, background, emails

PASSWORD, NEW = "secret123", "brand-new-pass"


@pytest.fixture
def outbox(monkeypatch):
    """The emails the app sends, caught instead of sent. The background step runs at once, so tests don't wait."""
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, html=None: sent.append(
        {"to": to, "subject": subject, "text": text, "html": html}) or True)
    real_start = background.start
    monkeypatch.setattr(background, "start", lambda coro: real_start(coro).result(timeout=10))
    return sent


def forgot(c, email, lang="fr", **kw):
    return c.post("/api/auth/forgot-password", json={"email": email, "lang": lang}, **kw)


def token_from(mail):
    link = next(w for w in mail["text"].split() if "/reset-password#" in w)
    assert link.startswith(f"{config.APP_URL}/reset-password#")
    return link.split("#", 1)[1]


def reset(c, token, password=NEW):
    return c.post("/api/auth/reset-password", json={"token": token, "password": password})


def test_same_answer_for_every_email_but_an_email_only_for_real_accounts(client, user, outbox):
    known, unknown = forgot(client, user["email"]), forgot(client, "nobody-here@example.com")
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json() == {"ok": True}
    assert [m["to"] for m in outbox] == [user["email"]]          # nothing to the address with no account


def test_the_email_in_each_language(client, user, outbox):
    for lang in ("fr", "en", "ar"):
        forgot(client, user["email"], lang)
    assert [m["subject"] for m in outbox] == [emails.RESET[x]["subject"] for x in ("fr", "en", "ar")]
    assert 'dir="rtl"' in outbox[2]["html"] and 'dir="ltr"' in outbox[0]["html"]
    assert all(f"{config.RESET_LINK_MINUTES} " in m["text"] for m in outbox)
    assert all(token_from(m) in m["html"] for m in outbox)       # the button carries the same link


def test_a_name_cant_put_html_into_the_email():
    mail = emails.password_reset("en", "<b>Sami</b>", "https://chouflyad.com/reset-password#t", 30)
    assert "<b>Sami</b>" not in mail["html"] and "&lt;b&gt;Sami&lt;/b&gt;" in mail["html"]


def test_the_link_uses_the_site_address_never_the_one_the_request_came_in_on(client, user, outbox):
    forgot(client, user["email"], headers={"Host": "evil.example", "X-Forwarded-Host": "evil.example"})
    assert "evil.example" not in outbox[0]["text"] + outbox[0]["html"]
    token_from(outbox[0])                                         # starts with APP_URL


def test_the_link_sets_a_new_password_logs_in_and_logs_out_every_other_device(client, user, outbox):
    phone = TestClient(app)
    with phone:
        assert phone.post("/api/auth/login", json={"email": user["email"], "password": PASSWORD}).status_code == 200
        forgot(client, user["email"])
        browser = TestClient(app)
        with browser:
            r = reset(browser, token_from(outbox[0]))
            assert r.status_code == 200 and r.json()["email"] == user["email"]
            assert browser.get("/api/auth/me").status_code == 200          # logged in where the link was used
        assert phone.get("/api/auth/me").status_code == 401                # logged out everywhere else
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": user["email"], "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": user["email"], "password": NEW}).status_code == 200


def test_the_link_works_only_once(client, user, outbox):
    forgot(client, user["email"])
    forgot(client, user["email"])                                 # two links asked: using one kills both
    first, second = token_from(outbox[0]), token_from(outbox[1])
    assert reset(client, first).status_code == 200
    for token in (first, second):
        r = reset(client, token, "another-pass-1")
        assert r.status_code == 400 and r.json()["detail"] == "reset_link_invalid"


def test_the_link_expires(client, user, outbox, monkeypatch):
    forgot(client, user["email"])
    real = time.time
    monkeypatch.setattr(accounts.time, "time", lambda: real() + config.RESET_LINK_MINUTES * 60 + 5)
    r = reset(client, token_from(outbox[0]))
    assert r.status_code == 400 and r.json()["detail"] == "reset_link_invalid"


def test_a_changed_or_made_up_link_is_refused(client, user, outbox):
    forgot(client, user["email"])
    token = token_from(outbox[0])
    for bad in (token[:-2] + ("AA" if token[-2:] != "AA" else "BB"), "made-up", token.replace(".", "x", 1)):
        assert reset(client, bad).json()["detail"] == "reset_link_invalid"
    assert reset(client, token).status_code == 200                # the real one still works


def test_the_new_password_follows_the_sign_up_rule(client, user, outbox):
    forgot(client, user["email"])
    r = reset(client, token_from(outbox[0]), "short")
    assert r.status_code == 422 and r.json()["detail"] == "weak_password"


def test_links_asked_per_email_and_per_address_are_limited(client, user, outbox):
    for _ in range(3):
        assert forgot(client, user["email"]).status_code == 202
    r = forgot(client, user["email"])
    assert r.status_code == 429 and r.json()["detail"] == "rate_limited"
    assert len(outbox) == 3
    for _ in range(3):                                            # the same for an email with no account
        forgot(client, "ghost@example.com")
    assert forgot(client, "ghost@example.com").status_code == 429


def test_the_admin_command_also_logs_out_every_device(client, user):
    assert client.get("/api/auth/me").status_code == 200
    accounts.set_password(user["email"], NEW)
    assert client.get("/api/auth/me").status_code == 401


def test_without_smtp_no_email_is_sent_and_the_page_answers_the_same(client, user, monkeypatch):
    monkeypatch.setattr(config, "SMTP_HOST", "")
    real_start = background.start
    monkeypatch.setattr(background, "start", lambda coro: real_start(coro).result(timeout=10))
    assert mailer.send("a@example.com", "s", "t") is False
    assert forgot(client, user["email"]).json() == {"ok": True}


def test_the_mailer_speaks_smtp(monkeypatch):
    seen = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            seen["server"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            seen["tls"] = True

        def login(self, user, password):
            seen["login"] = user

        def send_message(self, msg):
            seen["msg"] = msg

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    for k, v in {"SMTP_HOST": "smtp.example.com", "SMTP_PORT": 587, "SMTP_SECURITY": "starttls",
                 "SMTP_USER": "apikey", "MAIL_FROM": "chouflyAd <no-reply@chouflyad.com>"}.items():
        monkeypatch.setattr(config, k, v)
    assert mailer.send("sami@example.com", "Hello", "plain", "<p>html</p>") is True
    msg = seen["msg"]
    assert seen["server"] == ("smtp.example.com", 587) and seen["tls"] and seen["login"] == "apikey"
    assert msg["From"] == "chouflyAd <no-reply@chouflyad.com>" and msg["To"] == "sami@example.com"
    assert msg.get_body(("html",)).get_content().strip() == "<p>html</p>"
