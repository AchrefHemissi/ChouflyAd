"""Test setup: a throwaway data folder, test mode (no paid APIs), fixed secret."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="choufly-test-")
os.environ.update({
    "DATA_DIR": os.path.join(_tmp, "data"),
    "PROJECTS_DIR": os.path.join(_tmp, "projects"),
    "MOCK_MODE": "1",
    "SECRET_KEY": "test-secret",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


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
