import io
import zipfile

from fastapi.testclient import TestClient

from app.infrastructure import config
from app.main import app
from app.repositories import users as users_repo
from app.services import accounts
from app.services import projects as store
from tests.test_projects import SCRIPT, new_ad


def test_signup_requires_accepting_the_terms(client):
    r = client.post("/api/auth/signup", json={"email": "noterms@example.com", "password": "secret123"})
    assert r.status_code == 422 and r.json()["detail"] == "terms_required"
    r = client.post("/api/auth/signup", json={"email": "noterms@example.com", "password": "secret123", "accept_terms": False})
    assert r.json()["detail"] == "terms_required"


def test_signup_records_terms_but_not_voice_consent(client, user):
    me = client.get("/api/auth/me").json()
    assert me["terms_accepted"] is True and me["voice_consent"] is False


def test_recording_needs_voice_consent(client, user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    rec = [("audio", ("rec.webm", b"fake-audio", "audio/webm"))]
    r = client.post(f"/api/projects/{ad['id']}/lines/0/recording", files=rec)
    assert r.status_code == 403 and r.json()["detail"] == "voice_consent_required"
    assert client.post("/api/account/consent", json={"kind": "voice"}).json()["voice_consent"] is True
    r = client.post(f"/api/projects/{ad['id']}/lines/0/recording", files=rec)
    assert r.status_code == 200
    line = r.json()["script"]["lines"][0]
    assert line["recording"] and not line["converted"] and line["st"] == "idle"   # saved, not converted (not paid) yet


def test_export_contains_account_ads_and_files(client, user):
    ad = new_ad(client, "Export me")
    r = client.get("/api/account/export")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = z.namelist()
    assert "account.json" in names and f"ads/{ad['id']}/progress.json" in names
    assert f"ads/{ad['id']}/{ad['photos'][0]}" in names
    assert b"password" not in z.read("account.json") and b"fal_urls" not in z.read(f"ads/{ad['id']}/progress.json")
    assert not list(config.DATA_DIR.glob("choufly-export-*.zip"))   # temp file cleaned up


def test_delete_account_removes_everything(client, user):
    ad = new_ad(client)
    media = store.pdir(ad["id"])
    assert media.exists()
    assert client.request("DELETE", "/api/account", json={"password": "wrong-one"}).status_code == 403
    assert client.request("DELETE", "/api/account", json={"password": user["password"]}).status_code == 200
    assert not media.exists() and not store.exists(ad["id"])
    assert accounts.get_by_email(user["email"]) is None
    assert client.get("/api/auth/me").status_code == 401
    assert TestClient(app).post("/api/auth/login", json={"email": user["email"], "password": user["password"]}).status_code == 401


def test_delete_account_waits_for_running_jobs(client, user):
    ad = new_ad(client)
    with store.edit(ad["id"]) as s:
        s["actor"]["st"] = "running"
    r = client.request("DELETE", "/api/account", json={"password": user["password"]})
    assert r.status_code == 409 and store.exists(ad["id"])
