"""Regression tests for the security audit of 2026-12-07 (docs/security/2026-12-07-audit)."""
import io
import json
import os
import stat
import tempfile
import threading
import zipfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.infrastructure import config
from app.main import app
from app.services import actors, background, credits, generators, jobs, media, places, projects
from app.services.errors import AppError
from tests.test_projects import SCRIPT, new_ad


def _wait(pid: str, job: str) -> None:
    for _ in range(100):
        if not jobs.is_running(pid, job):
            return
        threading.Event().wait(0.05)
    raise AssertionError(f"{job} still running")


# ---- paid work: taken when the provider delivers; given back only when we could not save it
PLACE_PRICE = credits.PRICE["image"] * config.PLACE_IMAGE_OPTIONS


def _place_job(client, monkeypatch, fail_save=None):
    """Starts a place job whose provider delivers; `fail_save(n)` may raise on the n-th try to save."""
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)

    async def make_place(pid):
        return ["images/place_0.jpg"]
    monkeypatch.setattr(jobs.generators, "make_place", make_place)
    monkeypatch.setattr(jobs, "_RETRY_WAITS", (0, 0))
    tries = {"n": 0}
    real = jobs.prompts.place_text

    def place_text(*a, **k):          # the first thing the place's save does
        tries["n"] += 1
        if fail_save:
            fail_save(tries["n"])
        return real(*a, **k)
    monkeypatch.setattr(jobs.prompts, "place_text", place_text)
    assert client.post(f"/api/projects/{ad['id']}/place", json={}).status_code == 202
    _wait(ad["id"], "place")
    return ad, tries


def _bug(n):
    raise RuntimeError("a bug in saving")


def test_a_paid_step_we_could_not_save_is_given_back(client, user, monkeypatch):
    before = credits.status(user["id"])["balance"]
    ad, tries = _place_job(client, monkeypatch, _bug)
    assert tries["n"] == 1                                               # a bug: no point trying again
    assert credits.status(user["id"])["balance"] == before               # given back
    assert projects.load(ad["id"])["place"]["err"]["code"] == "refunded"
    assert client.get(f"/api/projects/{ad['id']}").json()["place"]["err"]["code"] == "refunded"   # shown to the person
    assert [h["status"] for h in credits.history(user["id"]) if h["ad_id"] == ad["id"]] == ["refunded"]


def test_saving_is_tried_again_after_a_passing_error(client, user, monkeypatch):
    def disk_hiccup(n):
        if n == 1:
            raise OSError("disk busy")
    before = credits.status(user["id"])["balance"]
    ad, tries = _place_job(client, monkeypatch, disk_hiccup)
    assert tries["n"] == 2 and projects.load(ad["id"])["place"]["st"] == "done"
    assert credits.status(user["id"])["balance"] == before - PLACE_PRICE   # delivered: paid


def test_past_the_daily_limit_a_refund_waits_for_an_admin(client, user, monkeypatch):
    monkeypatch.setattr(config, "AUTO_REFUNDS_PER_DAY", 1)
    before = credits.status(user["id"])["balance"]
    _place_job(client, monkeypatch, _bug)                                # given back at once
    ad, _ = _place_job(client, monkeypatch, _bug)                        # over the limit: waits
    assert credits.status(user["id"])["balance"] == before - PLACE_PRICE
    waiting = credits.unsaved_steps()["waiting"]
    h = next(h for h in waiting if h["ad_id"] == ad["id"])
    assert credits.usage(user["id"])["used_total"] >= PLACE_PRICE         # still counted as spent meanwhile
    credits.refund_by_admin(h["id"])
    assert credits.status(user["id"])["balance"] == before
    with pytest.raises(AppError):
        credits.refund_by_admin(h["id"])                                 # never twice


def test_a_refund_from_an_expired_pack_comes_back_as_a_new_pack(client, user):
    from app.repositories import credits as repo
    ad = new_ad(client)
    h = credits.hold(ad["id"], "test step", 5)
    credits.capture(h)
    g = repo.grants(user["id"])[0]
    with __import__("app.infrastructure.db", fromlist=["db"]).session() as s:
        from app.infrastructure.models import CreditGrant
        s.get(CreditGrant, g["id"]).expires_at = 1.0
    assert credits.refund_unsaved(h)
    assert any(x["pack"] == "refund" and x["left"] == 5 for x in repo.grants(user["id"]))


def test_admins_see_the_paid_steps_that_could_not_be_saved(client, user, monkeypatch):
    _place_job(client, monkeypatch, _bug)
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    r = client.get("/api/admin/refunds")
    assert r.status_code == 200 and r.json()["refunded"]
    assert client.post("/api/admin/refunds/999999").status_code == 404


def test_the_script_cannot_change_while_a_step_is_generating(client, user):
    ad = new_ad(client)
    assert client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT).status_code == 200
    with projects.edit(ad["id"]) as p:
        p["script"]["lines"][0]["st"] = "running"
    r = client.put(f"/api/projects/{ad['id']}/script", json={**SCRIPT, "lines": SCRIPT["lines"][::-1]})
    assert r.status_code == 409 and r.json()["detail"] == "ad_busy"


# ---- sessions
def test_a_deleted_accounts_cookie_does_not_open_the_next_account_with_its_number(client):
    old = TestClient(app)
    r = old.post("/api/auth/signup", json={"name": "Old", "email": "reuse-old@example.com",
                                           "password": "secret123", "accept_terms": True})
    uid = r.json()["id"]
    cookie = old.cookies.get(config.SESSION_COOKIE)
    assert old.request("DELETE", "/api/account", json={"password": "secret123"}).status_code == 200

    new = TestClient(app)
    r = new.post("/api/auth/signup", json={"name": "New", "email": "reuse-new@example.com",
                                           "password": "secret123", "accept_terms": True})
    if config.DATABASE_URL.startswith("sqlite"):
        assert r.json()["id"] == uid                     # SQLite gives the freed number again

    stale = TestClient(app)
    stale.cookies.set(config.SESSION_COOKIE, cookie)
    assert stale.get("/api/auth/me").status_code == 401
    assert stale.get("/api/auth/gate/app").status_code == 401
    assert new.get("/api/auth/me").json()["email"] == "reuse-new@example.com"


def test_without_secret_key_a_random_one_is_kept_private(monkeypatch, tmp_path):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    key, is_default = config._secret_key()
    assert is_default and len(key) >= 32 and key != "dev-only-change-me"
    f = tmp_path / ".secret_key"
    assert stat.S_IMODE(os.stat(f).st_mode) == 0o600
    assert config._secret_key() == (key, True)             # the same key after a restart
    monkeypatch.setenv("SECRET_KEY", "from-env")
    assert config._secret_key() == ("from-env", False)


# ---- uploads and ffmpeg
def test_ffmpeg_that_runs_too_long_is_stopped(monkeypatch):
    monkeypatch.setitem(media.TIMEOUT, "ffmpeg", 0.2)
    with pytest.raises(AppError) as e:
        media.run(["ffmpeg", "-v", "error", "-re", "-f", "lavfi", "-i", "anullsrc", "-t", "30", "-f", "null", "-"])
    assert e.value.code == "ffmpeg_failed" and e.value.ref


# ---- what leaves the server
def test_the_export_hides_provider_costs_like_the_app(client, user):
    ad = new_ad(client)
    with projects.edit(ad["id"]) as p:
        p["costs"] = [{"step": "actor image", "usd": 0.12, "at": 1}]
    z = zipfile.ZipFile(io.BytesIO(client.get("/api/account/export").content))
    state = json.loads(z.read(f"ads/{ad['id']}/progress.json"))
    assert "costs" not in state and "total_usd" not in state


@pytest.mark.parametrize("bad", ["../../v1/user", "abc/def", "a?b=1", "x" * 65])
def test_a_voice_id_cannot_reach_another_elevenlabs_path(client, user, bad):
    ad = new_ad(client)
    assert client.put(f"/api/projects/{ad['id']}", json={"voice_id": bad}).status_code == 422
    with pytest.raises(AppError) as e:
        old = config.ELEVENLABS_API_KEY
        config.ELEVENLABS_API_KEY = "key"
        try:
            generators._voice_id(bad)
        finally:
            config.ELEVENLABS_API_KEY = old
    assert e.value.code == "pick_voice"


# ---- brands
def _png() -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (40, 20), (200, 30, 30, 255)).save(b, "PNG")
    return b.getvalue()


def _logo_dirs() -> set[str]:
    return {d for d in os.listdir(tempfile.gettempdir()) if d.startswith("logo-")}


def test_logo_uploads_leave_no_temporary_folder(client, user):
    before = _logo_dirs()
    r = client.post("/api/brands", data={"name": "Tmp"}, files={"logo": ("logo.png", _png(), "image/png")})
    assert r.status_code == 201
    client.put(f"/api/brands/{r.json()['id']}", data={"name": "Tmp2"}, files={"logo": ("logo.png", _png(), "image/png")})
    assert _logo_dirs() == before


def test_someone_elses_brand_is_refused_before_its_logo_is_read(client, user, second_user):
    b = client.post("/api/brands", data={"name": "Mine"}).json()
    other = second_user()
    before = _logo_dirs()
    r = other.put(f"/api/brands/{b['id']}", data={"name": "Theirs"}, files={"logo": ("logo.png", _png(), "image/png")})
    assert r.status_code == 404 and _logo_dirs() == before


# ---- library pictures
def test_a_stale_library_number_never_overwrites_another_picture(client, user, monkeypatch, tmp_path):
    ad = new_ad(client)
    d = projects.pdir(ad["id"])
    (d / "images").mkdir(exist_ok=True)
    Image.new("RGB", (8, 8), (0, 0, 0)).save(d / "images" / "old.jpg")
    Image.new("RGB", (8, 8), (255, 255, 255)).save(d / "images" / "pick.jpg")
    for mod in (actors, places):
        kept = mod.keep(ad["id"], "images/old.jpg", user["id"], "someone")
        lib = mod.LIBRARY / kept["file"]
        original = lib.read_bytes()
        mod.replace_picture(ad["id"], kept["id"], "images/pick.jpg", user["id"], kept["created_at"] - 1)   # not that one
        mod.replace_picture(ad["id"], kept["id"], "images/pick.jpg", user["id"] + 1000, kept["created_at"])  # not theirs
        mod.replace_picture(ad["id"], kept["id"], "images/pick.jpg", user["id"], None)   # an ad from before the fix
        assert lib.read_bytes() == original
        mod.replace_picture(ad["id"], kept["id"], "images/pick.jpg", user["id"], kept["created_at"])
        assert lib.read_bytes() != original
