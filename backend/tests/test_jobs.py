from app.infrastructure import config
"""Clicking twice never starts (or charges) the same work twice."""
import threading

from app.services import background, credits, jobs, projects
from app.services.errors import AppError


def test_a_second_identical_job_is_refused_and_not_charged(client, user, monkeypatch):
    from tests.test_projects import new_ad
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3 hedhy"}],
                                                       "scenes": [{"type": "talking", "line": 0}]})
    gate = threading.Event()
    async def make_actor(pid):
        await background.to_thread(gate.wait, 5)
        return "images/actor_0.jpg"
    monkeypatch.setattr(jobs.generators, "make_actor", make_actor)
    before = credits.status(user["id"])["balance"]
    assert client.post(f"/api/projects/{ad['id']}/actor", json={"description": "A new face"}).status_code == 202
    assert projects.load(ad["id"])["actor"]["st"] == "running"          # shown at once, before the thread starts
    r = client.post(f"/api/projects/{ad['id']}/actor", json={"description": "A new face"})
    assert r.status_code == 409 and r.json()["detail"] == "already_running"
    price = credits.PRICE["image"] * config.ACTOR_IMAGE_OPTIONS        # the faces to choose from
    assert credits.status(user["id"])["held"] == price                  # set aside once, not twice
    gate.set()
    for _ in range(50):
        if not jobs.is_running(ad["id"], "actor"):
            break
        threading.Event().wait(0.05)
    assert credits.status(user["id"])["balance"] == before - price
    assert client.post(f"/api/projects/{ad['id']}/actor", json={"description": "A new face"}).status_code == 202   # free again once done


def test_the_one_take_and_a_line_never_run_together():
    jobs._running.add(("ad1", "voice line=2"))
    try:
        assert jobs.is_running("ad1", "voice take") and not jobs.is_running("ad1", "voice line=1")
        try:
            jobs._start("ad1", "voice take", lambda s, e: None, lambda: None)
            raise AssertionError("should be refused")
        except AppError as e:
            assert e.code == "already_running"
    finally:
        jobs._running.discard(("ad1", "voice line=2"))
