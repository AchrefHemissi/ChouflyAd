from fastapi.testclient import TestClient

from app.infrastructure import config
from app.main import app


def test_signup_logs_in(client, user):
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["email"] == user["email"]


def test_signup_rejects_bad_input(client):
    assert client.post("/api/auth/signup", json={"email": "nope", "password": "secret123", "accept_terms": True}).json()["detail"] == "bad_email"
    assert client.post("/api/auth/signup", json={"email": "a@b.co", "password": "short", "accept_terms": True}).json()["detail"] == "weak_password"


def test_email_is_unique_and_case_insensitive(client, user):
    r = client.post("/api/auth/signup", json={"email": user["email"].upper(), "password": "another123", "accept_terms": True})
    assert r.status_code == 409 and r.json()["detail"] == "email_taken"


def test_logout_then_login(client, user):
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "wrong-pass"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
    assert r.status_code == 200 and r.json()["id"] == user["id"]


def test_login_is_throttled(client, user):
    client.post("/api/auth/logout")
    codes = [client.post("/api/auth/login", json={"email": user["email"], "password": "bad-pass-x"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_password_is_not_stored_in_plain_text(user):
    from app.repositories import users as users_repo
    _, stored = users_repo.get_password_hash(user["email"])
    assert stored.startswith("scrypt$") and user["password"] not in stored


def test_pages_redirect_by_login_state(client, user):
    assert client.get("/").status_code == 200
    assert client.get("/login", follow_redirects=False).headers["location"] == "/app"
    anon = TestClient(app)
    assert anon.get("/app", follow_redirects=False).headers["location"] == "/login"
    assert anon.get("/api/projects").status_code == 401


def test_page_gate_answers_like_the_pages(client, user, monkeypatch):
    # what frontend/nginx.conf asks before serving /app, /admin, /login and /signup
    anon = TestClient(app)
    assert [anon.get(f"/api/auth/gate/{p}").status_code for p in ("app", "admin", "login")] == [401, 401, 204]
    assert [client.get(f"/api/auth/gate/{p}").status_code for p in ("app", "admin", "login")] == [204, 403, 403]
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    assert client.get("/api/auth/gate/admin").status_code == 204
    assert client.get("/api/auth/gate/other").status_code == 404


def test_static_files_are_revalidated(client):
    r = client.get("/static/js/i18n.js")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    etag = r.headers["etag"]
    assert client.get("/static/js/i18n.js", headers={"If-None-Match": etag}).status_code == 304
