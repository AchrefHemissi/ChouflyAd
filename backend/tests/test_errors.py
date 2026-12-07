"""Errors reach the person as codes (translated by the UI); the details go to the logs only."""
import logging

import requests

from app.services import background, errors, jobs, projects
from app.services.errors import AppError, provider_error
from tests.test_projects import new_ad


def test_every_error_has_the_same_clean_shape(client, user):
    r = client.get("/api/projects/does-not-exist")
    assert r.status_code == 404
    assert r.json() == {"detail": "not_found", "params": {}, "ref": None}
    assert r.headers["X-Request-ID"]

    r = client.get("/api/no-such-route")
    assert r.status_code == 404 and r.json()["detail"] == "not_found"

    r = client.put("/api/projects/x/script", json={"oops": True})
    assert r.status_code in (404, 422) and r.json()["detail"] in ("not_found", "invalid_input")


def test_script_errors_carry_a_code_and_params(client, user):
    ad = new_ad(client)
    bad = {"actor_prompt": "", "lines": [{"text": "  "}],
           "scenes": [{"type": "talking", "line": 0, "image_prompt": "", "motion_prompt": "", "overlay": "", "duration": 3}]}
    r = client.put(f"/api/projects/{ad['id']}/script", json=bad)
    assert r.status_code == 400
    assert r.json()["detail"] == "line_empty" and r.json()["params"] == {"n": 1}


def test_file_too_large_says_the_limit(client, user, monkeypatch):
    from app.presentation.routers import projects as router

    ad = new_ad(client)
    monkeypatch.setattr(router, "MAX_IMAGE", 10)
    r = client.post(f"/api/projects/{ad['id']}/photos", files=[("photos", ("p.png", b"x" * 100, "image/png"))])
    assert r.status_code == 413 and r.json()["detail"] == "file_too_large" and "mb" in r.json()["params"]


def test_a_crash_shows_nothing_and_logs_the_traceback_with_its_ref(client, user, monkeypatch, caplog):
    def boom(_owner):
        raise RuntimeError("internal detail sk-live-123 /home/server/path")

    monkeypatch.setattr(projects, "summaries_for", boom)
    with caplog.at_level(logging.ERROR, logger="choufly.http"):
        r = client.get("/api/projects")
    assert r.status_code == 500
    body = r.json()
    assert body["detail"] == "try_again" and body["ref"] is None                     # no ref on screen
    assert "sk-live" not in r.text and "RuntimeError" not in r.text and "/home" not in r.text
    record = next(rec for rec in caplog.records if r.headers["X-Request-ID"] in rec.getMessage())
    assert record.exc_info and "sk-live-123" in str(record.exc_info[1])


def test_provider_failures_are_recognised(caplog):
    with caplog.at_level(logging.WARNING, logger="choufly.errors"):
        quota = provider_error("fal", text="User is locked. Reason: Exhausted balance. Top up at fal.ai/dashboard/billing.")
    assert quota.code == "provider_quota" and quota.params == {"service": "fal.ai"} and quota.ref
    assert "Exhausted balance" not in str(quota.as_status())
    assert quota.ref in caplog.text and "Exhausted balance" in caplog.text      # the detail is in the log only

    assert provider_error("elevenlabs", status=401, text="Unauthorized").code == "provider_auth"
    assert provider_error("elevenlabs", status=404, text='{"detail":{"status":"voice_not_found"}}').code == "voice_not_found"
    assert provider_error("elevenlabs", status=429, text="rate limit").code == "provider_busy"
    assert provider_error("fal", status=422, text="content policy violation").code == "provider_rejected"
    assert provider_error("fal", status=422, text="field required: image_url").code == "provider_error"   # our bug, not theirs
    assert provider_error("fal", exc=requests.ConnectionError("down")).code == "provider_unavailable"
    assert provider_error("anthropic", status=503, text="overloaded").code == "provider_unavailable"
    assert provider_error("fal", text="something odd").code == "provider_error"


def test_a_failed_job_stores_a_code_not_a_message(client, user, caplog):
    ad = new_ad(client)
    pid = ad["id"]

    def set_actor(s, e):
        with projects.edit(pid) as p:
            p["actor"]["st"], p["actor"]["err"] = s, e

    def quota():
        raise provider_error("fal", text="User is locked. Reason: Exhausted balance")

    background.run(jobs._run(pid, "actor", set_actor, quota))
    err = projects.load(pid)["actor"]["err"]
    assert err["code"] == "provider_quota" and err["params"] == {"service": "fal.ai"} and len(err["ref"]) == 8
    shown = client.get(f"/api/projects/{pid}").json()["actor"]["err"]
    assert shown is None and projects.load(pid)["actor"]["st"] == "error"   # nothing about it reaches the person; the ref stays in the logs

    def crash():
        raise KeyError("scenes")

    with caplog.at_level(logging.ERROR, logger="choufly.jobs"):
        background.run(jobs._run(pid, "actor", set_actor, crash))
    err = projects.load(pid)["actor"]["err"]
    assert err["code"] == "unexpected" and err["ref"]
    assert any(err["ref"] in r.getMessage() and r.exc_info for r in caplog.records)

    # a client is told nothing about it (the step shows as failed); the ref is in the logs
    shown = client.get(f"/api/projects/{pid}").json()["actor"]["err"]
    assert shown is None


def test_expected_errors_have_no_ref_until_a_job_fails():
    e = AppError("record_first", n=2)
    assert e.as_status() == {"code": "record_first", "params": {"n": 2}}
    assert errors.status("voice_changed") == {"code": "voice_changed", "params": {}}


def test_no_false_no_credit_alarm():
    """A stray word must not turn another error into 'no credit left' (it happened)."""
    for text in ("insufficient image resolution", "credit card field is not supported", "unbalanced quotes in prompt",
                 "Error: audio duration exceeds the quota of 30 seconds per request"):
        assert provider_error("fal", text=text).code != "provider_quota", text
    for text in ("User is locked. Reason: Exhausted balance. Top up your balance at fal.ai/dashboard/billing.",
                 "Insufficient balance", "You have run out of credits"):
        assert provider_error("fal", text=text).code == "provider_quota", text


def test_the_app_never_names_our_suppliers_not_even_to_admins(client, user, monkeypatch):
    from app.infrastructure import config
    from app.presentation.routers import system
    from app.services import generators

    def no_credit():
        raise provider_error("elevenlabs", status=402, text="payment required")

    monkeypatch.setattr(generators, "list_voices", no_credit)
    r = client.get("/api/voices")
    assert r.status_code == 502 and r.json()["detail"] == "try_again" and r.json()["params"] == {} and r.json()["ref"] is None
    assert "ElevenLabs" not in r.text and "credit" not in r.text.lower()

    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    r = client.get("/api/voices")
    assert r.json()["detail"] == "try_again" and "ElevenLabs" not in r.text and "credit" not in r.text.lower()
    alerts = client.get("/api/admin/costs?days=1").json()["alerts"]          # the real problem: on /admin
    assert any(a["code"] == "provider_quota" and a["service"] == "ElevenLabs" for a in alerts)


def test_admins_get_an_alert_for_problems_only_they_can_fix(client, user, monkeypatch):
    from app.infrastructure import config

    provider_error("fal", text="User is locked. Reason: Exhausted balance")
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    alerts = client.get("/api/admin/costs?days=1").json()["alerts"]
    assert any(a["code"] == "provider_quota" and a["service"] == "fal.ai" and a["count"] >= 1 for a in alerts)


def test_no_part_of_an_ad_leaks_a_supplier_error(client, user, monkeypatch):
    from app.infrastructure import config

    pid = new_ad(client)["id"]
    leaked = provider_error("fal", status=401, text="bad key").as_status()
    with projects.edit(pid) as p:
        p.setdefault("place", {"image": "", "options": [], "st": "idle", "err": "", "description": ""})
        for part in ("actor", "place", "final"):
            p[part]["st"], p[part]["err"] = "error", leaked
    for admin in (False, True):
        monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()} if admin else set())
        r = client.get(f"/api/projects/{pid}")
        assert all(r.json()[part]["err"] is None for part in ("actor", "place", "final")), admin
        assert "fal.ai" not in r.text and "provider" not in r.text, admin
