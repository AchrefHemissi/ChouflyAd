"""Errors reach the person as codes (translated by the UI); the details go to the logs only."""
import logging

import requests

from app.services import errors, jobs, projects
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


def test_a_crash_shows_a_reference_and_logs_the_traceback(client, user, monkeypatch, caplog):
    def boom(_owner):
        raise RuntimeError("internal detail sk-live-123 /home/server/path")

    monkeypatch.setattr(projects, "summaries_for", boom)
    with caplog.at_level(logging.ERROR, logger="choufly.http"):
        r = client.get("/api/projects")
    assert r.status_code == 500
    body = r.json()
    assert body["detail"] == "unexpected" and body["ref"] == r.headers["X-Request-ID"]
    assert "sk-live" not in r.text and "RuntimeError" not in r.text and "/home" not in r.text
    record = next(rec for rec in caplog.records if body["ref"] in rec.getMessage())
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

    jobs._run(pid, "actor", set_actor, quota)
    err = projects.load(pid)["actor"]["err"]
    assert err["code"] == "provider_quota" and err["params"] == {"service": "fal.ai"} and len(err["ref"]) == 8

    def crash():
        raise KeyError("scenes")

    with caplog.at_level(logging.ERROR, logger="choufly.jobs"):
        jobs._run(pid, "actor", set_actor, crash)
    err = projects.load(pid)["actor"]["err"]
    assert err["code"] == "unexpected" and err["ref"]
    assert any(err["ref"] in r.getMessage() and r.exc_info for r in caplog.records)

    # what the UI reads back is the same clean value
    assert client.get(f"/api/projects/{pid}").json()["actor"]["err"] == err


def test_expected_errors_have_no_ref_until_a_job_fails():
    e = AppError("record_first", n=2)
    assert e.as_status() == {"code": "record_first", "params": {"n": 2}}
    assert errors.status("voice_changed") == {"code": "voice_changed", "params": {}}
