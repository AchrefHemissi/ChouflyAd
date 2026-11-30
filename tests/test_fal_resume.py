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


def test_a_short_line_is_sent_padded_to_the_models_minimum(client, user, monkeypatch):
    import subprocess
    from app.services import media
    ad = new_ad(client)
    pid = ad["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3"}], "scenes": [{"type": "talking", "line": 0}]})
    d = projects.pdir(pid)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=2", str(d / "audio" / "v0.mp3")], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=540x960", "-frames:v", "1", str(d / "images" / "a.jpg")], check=True)
    with projects.edit(pid) as p:
        p["script"]["lines"][0].update(converted="audio/v0.mp3", duration=2.0, st="done")
        p["script"]["scenes"][0]["image"] = "images/a.jpg"
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setitem(config.TIERS[config.QUALITY], "lipsync_min", 4.0)
    sent = {}
    monkeypatch.setattr(generators, "_fal_url", lambda pid, rel: rel)
    monkeypatch.setattr(generators, "_fal", lambda model, args, pid="", slot="": (sent.update(args) or {"video": {"url": "x"}}, "r1"))
    monkeypatch.setattr(generators, "_download", lambda url, dst, tries=3: subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=720x1280:d=4.6", str(dst)], check=True) and dst)
    monkeypatch.setattr(generators.costs, "fal_call", lambda *a, **k: None)
    generators.make_scene_clip(pid, 0)
    assert sent["audio_url"] != "audio/v0.mp3"                     # a padded copy was sent…
    assert media.duration(d / sent["audio_url"]) >= 4.0            # …at least 4 s long
