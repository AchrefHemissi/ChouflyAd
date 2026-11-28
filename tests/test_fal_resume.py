"""A result fal billed us for is collected, never paid for twice."""
import fal_client
import pytest

from app.infrastructure import config
from app.services import generators, projects
from app.services.errors import AppError
from tests.test_projects import new_ad


class FakeFal:
    def __init__(self):
        self.submitted, self.done = 0, False

    def submit(self, model, arguments):
        self.submitted += 1
        return type("H", (), {"request_id": f"req{self.submitted}"})()

    def status(self, model, rid):
        return fal_client.Completed(logs=None, metrics={}) if self.done else fal_client.InProgress(logs=None)

    def result(self, model, rid):
        return {"images": [{"url": f"https://fal.example/{rid}.jpg"}]}


@pytest.fixture
def fal(monkeypatch):
    f = FakeFal()
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "FAL_KEY", "test")
    for name in ("submit", "status", "result"):
        monkeypatch.setattr(fal_client, name, getattr(f, name))
    monkeypatch.setattr(generators.time, "sleep", lambda s: None)
    return f


def test_a_slow_result_is_collected_on_the_next_click_without_paying_again(client, user, fal, monkeypatch):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "a"}], "scenes": [{"type": "talking", "line": 0}]})
    costs, downloads = [], []
    monkeypatch.setattr(generators.costs, "fal_call", lambda *a, **k: costs.append(a[3]))
    monkeypatch.setattr(generators, "_download", lambda url, dst, tries=3: downloads.append(url) or dst.write_bytes(b"jpg") or dst)

    monkeypatch.setattr(config, "FAL_WAIT", 0)                 # we stop waiting at once
    with pytest.raises(AppError) as e:
        generators.make_actor(ad["id"])
    assert e.value.code == "provider_slow" and fal.submitted == 1 and costs == []

    fal.done = True                                             # fal finished meanwhile
    monkeypatch.setattr(config, "FAL_WAIT", 60)
    generators.make_actor(ad["id"])
    assert fal.submitted == 1                                   # the same request, collected
    assert costs == ["req1"] and downloads == ["https://fal.example/req1.jpg"]
    assert not projects.load(ad["id"]).get("pending")          # nothing left to collect

    generators.make_actor(ad["id"])                             # asking for a new actor: a new request
    assert fal.submitted == 2


def test_a_failed_download_is_retried_from_the_same_paid_result(client, user, fal, monkeypatch):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "a"}], "scenes": [{"type": "talking", "line": 0}]})
    fal.done = True
    costs = []
    monkeypatch.setattr(generators.costs, "fal_call", lambda *a, **k: costs.append(a[3]))
    fails = {"n": 1}

    def download(url, dst, tries=3):
        if fails["n"]:
            fails["n"] -= 1
            raise AppError("provider_error")
        dst.write_bytes(b"jpg")
        return dst
    monkeypatch.setattr(generators, "_download", download)
    with pytest.raises(AppError):
        generators.make_actor(ad["id"])
    generators.make_actor(ad["id"])
    assert fal.submitted == 1 and costs == ["req1"]             # billed once, recorded once
