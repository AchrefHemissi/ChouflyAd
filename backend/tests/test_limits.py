"""Rate limits (#25): the RULES table of services/limits.py, and the real visitor address they count."""
import dataclasses
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.infrastructure import config
from app.infrastructure.ratelimit import MemoryCounter
from app.main import app, create_app
from app.services import limits

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "secret123"


@pytest.fixture
def rule(monkeypatch):
    """rule("requests", 3): that rule with a smaller number, for one test."""
    def set_rule(name, limit):
        monkeypatch.setitem(limits.RULES, name, dataclasses.replace(limits.RULES[name], limit=limit))
    return set_rule


def visitor(ip):
    """A browser at this address (the address nginx passes on to the backend)."""
    c = TestClient(app, client=(ip, 50000))
    c.__enter__()
    return c


def signup(c, email):
    r = c.post("/api/auth/signup", json={"name": "A", "email": email, "password": PASSWORD, "accept_terms": True})
    assert r.status_code == 201, r.text
    return r.json()


def refused(r, code="rate_limited"):
    assert r.status_code == 429, r.text
    assert r.json()["detail"] == code
    assert int(r.headers["Retry-After"]) >= 1
    return r.json()["params"]


# ---------------------------------------------------------------- the counter
def test_the_counter_lets_a_hit_in_again_once_the_window_has_passed(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("app.infrastructure.ratelimit.time.monotonic", lambda: clock[0])
    c = MemoryCounter()
    assert c.hit("k", 2, 60) == 0
    clock[0] += 10
    assert c.hit("k", 2, 60) == 0
    assert c.hit("k", 2, 60) == 50             # the first hit leaves the window in 50 s
    clock[0] += 50
    assert c.hit("k", 2, 60) == 0
    assert c.wait("other", 2, 60) == 0         # keys are counted apart
    c.forget("k")
    assert c.wait("k", 1, 60) == 0


def test_the_counter_forgets_keys_nobody_uses(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("app.infrastructure.ratelimit.time.monotonic", lambda: clock[0])
    c = MemoryCounter(sweep_every=100)
    for i in range(50):
        c.add(f"ip:{i}", 60)
    clock[0] += 200
    c.add("ip:new", 60)
    assert list(c._hits) == ["ip:new"]


# ---------------------------------------------------------------- rule "requests": per address
def test_too_many_requests_from_one_address(rule):
    rule("requests", 3)
    a, b = visitor("198.51.100.1"), visitor("198.51.100.2")
    for _ in range(5):
        assert a.get("/healthz").status_code == 200                 # not counted
        assert a.get("/files/x/nothing.png").status_code != 429     # the media files: not counted
    for _ in range(3):
        assert a.get("/api/auth/me").status_code == 401
    params = refused(a.get("/api/auth/me"))
    assert params["minutes"] == 1 and 1 <= params["wait"] <= 60
    assert b.get("/api/auth/me").status_code == 401                 # another address isn't slowed


# ---------------------------------------------------------------- rule "auth": log-in and sign-up, per address
def test_log_in_and_sign_up_have_a_stricter_limit(rule):
    rule("auth", 2)
    a = visitor("198.51.100.3")
    assert a.post("/api/auth/login", json={"email": "x@example.com", "password": "wrong-one"}).status_code == 401
    signup(a, "auth-limit@example.com")
    for _ in range(3):
        assert a.get("/api/auth/me").status_code == 200             # other routes don't count
    assert a.post("/api/auth/logout").status_code == 200
    refused(a.post("/api/auth/login", json={"email": "auth-limit@example.com", "password": PASSWORD}))


# ---------------------------------------------------------------- rule "password"
def test_five_wrong_passwords_then_wait_15_minutes_but_only_at_that_address():
    owner = visitor("198.51.100.4")
    signup(owner, "victim@example.com")
    owner.post("/api/auth/logout")
    attacker = visitor("203.0.113.9")
    wrong = {"email": "victim@example.com", "password": "guess-123"}
    assert [attacker.post("/api/auth/login", json=wrong).status_code for _ in range(5)] == [401] * 5
    params = refused(attacker.post("/api/auth/login", json={**wrong, "password": PASSWORD}), "too_many_attempts")
    assert params["minutes"] == 15
    # the owner, at their own address, isn't locked out
    assert owner.post("/api/auth/login", json={**wrong, "password": PASSWORD}).status_code == 200


def test_the_right_password_clears_the_wrong_ones():
    a = visitor("198.51.100.5")
    signup(a, "typo@example.com")
    a.post("/api/auth/logout")
    for _ in range(4):
        assert a.post("/api/auth/login", json={"email": "typo@example.com", "password": "typo-123"}).status_code == 401
    assert a.post("/api/auth/login", json={"email": "typo@example.com", "password": PASSWORD}).status_code == 200
    a.post("/api/auth/logout")
    for _ in range(4):
        assert a.post("/api/auth/login", json={"email": "typo@example.com", "password": "typo-123"}).status_code == 401


def test_deleting_the_account_counts_wrong_passwords_too():
    a = visitor("198.51.100.6")
    signup(a, "delete-me@example.com")
    for _ in range(5):
        assert a.request("DELETE", "/api/account", json={"password": "guess-123"}).status_code == 403
    refused(a.request("DELETE", "/api/account", json={"password": PASSWORD}), "too_many_attempts")
    assert a.get("/api/auth/me").status_code == 200                 # still there


# ---------------------------------------------------------------- rule "heavy": per account
def test_heavy_work_per_account(rule):
    rule("heavy", 2)
    a, b = visitor("198.51.100.7"), visitor("198.51.100.7")        # two accounts at the same address
    signup(a, "heavy-a@example.com")
    signup(b, "heavy-b@example.com")
    for _ in range(2):
        assert a.post("/api/projects", data={"name": "Ad"}).status_code == 201
    params = refused(a.post("/api/projects", data={"name": "Ad"}))
    assert params["minutes"] == 60
    assert a.get("/api/projects").status_code == 200                # light routes still work
    assert b.post("/api/projects", data={"name": "Ad"}).status_code == 201     # another account isn't slowed


def _upload_routes():
    """Every route of the app that takes a file upload, as "METHOD /path" (read from the app's OpenAPI schema)."""
    import json
    schema = app.openapi()
    out = []
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            form = op.get("requestBody", {}).get("content", {}).get("multipart/form-data")
            if form:
                fields = json.dumps(schema["components"]["schemas"].get(form["schema"].get("$ref", "").split("/")[-1], {}))
                if "binary" in fields or "octet-stream" in fields:
                    out.append(f"{method.upper()} {path}")
    return out


def test_every_upload_route_is_listed_as_heavy():
    uploads = _upload_routes()
    assert len(uploads) >= 8
    missing = [r for r in uploads if not limits.is_heavy(r.split()[0], re.sub(r"\{[^}]+\}", "7", r.split()[1]))]
    assert not missing, f"add these to HEAVY_ROUTES in services/limits.py: {missing}"
    assert limits.is_heavy("POST", "/api/projects/abc/final")       # the video build
    assert limits.is_heavy("GET", "/api/account/export")            # the zip of everything


def test_nginx_allows_big_bodies_on_every_upload_route_and_only_there():
    line = next(ln for ln in (ROOT / "deploy/nginx/nginx.conf").read_text().splitlines()
                if ln.strip().startswith("location ~ ^/api/(projects"))
    nginx_uploads = re.compile(line.split("location ~", 1)[1].rsplit("{", 1)[0].strip())
    for r in _upload_routes():
        path = re.sub(r"\{[^}]+\}", "7", r.split()[1])
        assert nginx_uploads.match(path), f"{path} takes uploads: add it to UPLOAD_ROUTES in deploy/nginx/nginx.conf"
    for path in ("/api/projects/7/script", "/api/projects/7/script/plan", "/api/auth/login", "/api/account"):
        assert not nginx_uploads.match(path), f"{path} takes JSON: it must keep nginx's 1 MB limit"


def test_at_most_10_photos_per_upload_and_nothing_is_saved_when_refused(client, user):
    before = len(client.get("/api/projects").json())
    photos = [("photos", (f"p{i}.jpg", b"x", "image/jpeg")) for i in range(11)]
    r = client.post("/api/projects", data={"name": "Ad"}, files=photos)
    assert r.status_code == 400 and r.json() == {"detail": "too_many_files", "params": {"max": 10}, "ref": None}
    assert len(client.get("/api/projects").json()) == before


# ---------------------------------------------------------------- the API's map is off when live
def test_the_api_docs_are_off_when_the_app_is_live(monkeypatch):
    monkeypatch.setattr(config, "API_DOCS", False)
    with TestClient(create_app()) as c:
        assert c.get("/api/docs").status_code == 404
        assert c.get("/api/openapi.json").status_code == 404
        assert c.get("/openapi.json").status_code == 404
    monkeypatch.setattr(config, "API_DOCS", True)
    with TestClient(create_app()) as c:
        assert c.get("/api/docs").status_code == 200


# ---------------------------------------------------------------- the real address
def test_nobody_but_nginx_can_choose_the_address_the_backend_sees():
    """The settings that make the address come from the connection, not from a header a visitor wrote."""
    compose = (ROOT / "docker-compose.yml").read_text()

    def value(name):
        found = re.findall(rf"^\s*{name}:\s*([0-9.]+)", compose, re.M)
        assert len(found) == 1, name
        return found[0]
    assert value("FORWARDED_ALLOW_IPS") == value("ipv4_address")       # the backend believes nginx only
    assert value("TRUSTED_PROXY") == value("gateway")                  # nginx believes Caddy (the gateway) only
    start = (ROOT / "backend/Dockerfile").read_text().rsplit("\nCMD ", 1)[1]     # the command that starts the backend
    assert "--forwarded-allow-ips" not in start and '"*"' not in start          # trust comes from FORWARDED_ALLOW_IPS
    proxy = (ROOT / "deploy/nginx/proxy.inc").read_text()
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in proxy
    assert "$proxy_add_x_forwarded_for" not in proxy.split("never", 1)[0]
    nginx = (ROOT / "deploy/nginx/nginx.conf").read_text()
    assert "set_real_ip_from ${TRUSTED_PROXY};" in nginx and "real_ip_recursive off;" in nginx


@pytest.mark.parametrize("peer,header,seen", [
    ("10.231.42.10", "198.51.100.7", "198.51.100.7"),    # from nginx: the address nginx took from the connection
    ("203.0.113.5", "1.2.3.4", "203.0.113.5"),           # from anyone else: the header is ignored
    ("10.231.42.10", "1.2.3.4, 198.51.100.7", "198.51.100.7"),
])
def test_uvicorn_believes_the_header_only_from_nginx(peer, header, seen):
    import asyncio

    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
    got = {}

    async def inner(scope, receive, send):
        got["client"] = scope["client"][0]

    mw = ProxyHeadersMiddleware(inner, trusted_hosts="10.231.42.10")
    scope = {"type": "http", "client": (peer, 1234), "headers": [(b"x-forwarded-for", header.encode())],
             "scheme": "http"}
    asyncio.run(mw(scope, None, None))
    assert got["client"] == seen
