"""Test setup: a throwaway data folder, test mode (no paid APIs), fixed secret."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="choufly-test-")
os.environ.update({
    "DATA_DIR": os.path.join(_tmp, "data"),
    "PROJECTS_DIR": os.path.join(_tmp, "projects"),
    "MOCK_MODE": "1",
    "SECRET_KEY": "test-secret",
    # Rate limits off: the tests make many accounts and requests from one address. test_limits.py turns them on.
    **{k: "0" for k in ("RATE_REQUESTS_PER_MIN", "RATE_AUTH_PER_MIN", "RATE_HEAVY_PER_HOUR")},
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    """Each test starts with no hits counted."""
    from app.infrastructure.ratelimit import counter
    counter.reset()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


_n = 0


@pytest.fixture
def user(client):
    """A freshly signed-up, logged-in user."""
    global _n
    _n += 1
    email = f"user{_n}@example.com"
    r = client.post("/api/auth/signup", json={"name": f"User {_n}", "email": email, "password": "secret123", "accept_terms": True})
    assert r.status_code == 201, r.text
    return {**r.json(), "password": "secret123"}


@pytest.fixture
def second_user():
    """Makes another account, logged in on its own client (its own cookies)."""
    clients = []

    def make():
        global _n
        _n += 1
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        r = c.post("/api/auth/signup", json={"name": f"User {_n}", "email": f"user{_n}@example.com",
                                             "password": "secret123", "accept_terms": True})
        assert r.status_code == 201, r.text
        return c
    yield make
    for c in clients:
        c.__exit__(None, None, None)
