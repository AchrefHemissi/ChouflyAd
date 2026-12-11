"""The login cookie carries its deadline (#14): a clock going back never logs anyone out."""
import base64
import json
import time

import itsdangerous

from app.infrastructure import config
from app.presentation import sessions

COOKIE = config.SESSION_COOKIE


def _clock(monkeypatch, shift):
    """Moves the whole clock by `shift` seconds, as WSL or a server does when it corrects its time."""
    real = time.time
    monkeypatch.setattr(sessions.time, "time", lambda: real() + shift)


def test_the_clock_going_back_never_logs_anyone_out(client, user, monkeypatch):
    assert client.get("/api/auth/me").status_code == 200
    _clock(monkeypatch, -2)                       # the jumps measured on WSL: about a second
    assert client.get("/api/auth/me").status_code == 200
    _clock(monkeypatch, -3600)                    # even an hour
    assert client.get("/api/auth/me").status_code == 200


def test_a_login_expires_after_the_session_age_without_a_visit(client, user, monkeypatch):
    assert client.get("/api/auth/me").status_code == 200
    _clock(monkeypatch, config.SESSION_MAX_AGE - 60)
    assert client.get("/api/auth/me").status_code == 200       # a visit before the deadline moves it forward
    _clock(monkeypatch, 2 * config.SESSION_MAX_AGE)
    assert client.get("/api/auth/me").status_code == 401


def test_nobody_can_move_the_deadline_or_change_the_session(client, user):
    signed = client.cookies[COOKIE]
    data, deadline, sig = signed.rsplit(".", 2)
    later = str(int(deadline) + 10 * 365 * 86400)
    someone_else = base64.b64encode(b'{"uid": 1}').decode()
    for forged in (f"{data}.{later}.{sig}",                   # a later deadline
                   f"{someone_else}.{deadline}.{sig}"):       # someone else's account
        client.cookies.set(COOKIE, forged)
        assert client.get("/api/auth/me").status_code == 401


def test_an_old_cookie_signed_with_its_making_time_is_not_valid(client, user):
    """Cookies from before #14 (Starlette's TimestampSigner): everyone logs in again once."""
    data = base64.b64encode(json.dumps({"uid": user["id"], "since": 0}).encode())
    old = itsdangerous.TimestampSigner(config.SECRET_KEY).sign(data).decode()
    client.cookies.set(COOKIE, old)
    assert client.get("/api/auth/me").status_code == 401
