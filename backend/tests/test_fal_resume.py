"""A result fal billed us for is collected, never paid for twice."""
import fal_client
import pytest

from app.infrastructure import config
from app.services import background, generators, projects
from app.services.errors import AppError
from tests.aio import aio
from tests.test_projects import new_ad


class FakeFal:
    def __init__(self):
        self.submitted, self.done = 0, False

    async def submit(self, model, arguments):
        self.submitted += 1
        return type("H", (), {"request_id": f"req{self.submitted}"})()

    async def status(self, model, rid):
        return fal_client.Completed(logs=None, metrics={}) if self.done else fal_client.InProgress(logs=None)

    async def result(self, model, rid):
        return {"images": [{"url": f"https://fal.example/{rid}.jpg"}]}


@pytest.fixture
def fal(monkeypatch):
    f = FakeFal()
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "FAL_KEY", "test")
    for name in ("submit", "status", "result"):
        monkeypatch.setattr(fal_client, f"{name}_async", getattr(f, name))
    monkeypatch.setattr(generators, "POLL", 0)
    return f


def test_a_slow_result_is_collected_on_the_next_click_without_paying_again(client, user, fal, monkeypatch):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "a"}], "scenes": [{"type": "talking", "line": 0}]})
    costs, downloads = [], []
    monkeypatch.setattr(generators.costs, "fal_call", lambda *a, **k: costs.append(a[3]))
    monkeypatch.setattr(generators, "_download", aio(lambda url, dst, tries=3: downloads.append(url) or dst.write_bytes(b"jpg") or dst))

    monkeypatch.setattr(config, "FAL_WAIT", 0)                 # we stop waiting at once
    with pytest.raises(AppError) as e:
        background.run(generators.make_actor(ad["id"]))
    assert e.value.code == "provider_slow" and fal.submitted == 1 and costs == []

    fal.done = True                                             # fal finished meanwhile
    monkeypatch.setattr(config, "FAL_WAIT", 60)
    background.run(generators.make_actor(ad["id"]))
    assert fal.submitted == 1                                   # the same request, collected
    assert costs == ["req1"] and downloads == ["https://fal.example/req1.jpg"]
    assert not projects.load(ad["id"]).get("pending")          # nothing left to collect

    background.run(generators.make_actor(ad["id"]))                             # asking for a new actor: a new request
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
    monkeypatch.setattr(generators, "_download", aio(download))
    with pytest.raises(AppError):
        background.run(generators.make_actor(ad["id"]))
    background.run(generators.make_actor(ad["id"]))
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
    for q in config.TIERS:
        monkeypatch.setitem(config.TIERS[q], "lipsync_min", 4.0)
    monkeypatch.setattr(config, "FAL_LIPS_MODEL", "")              # only the first step here (the lips: test_lips.py)
    sent = {}
    monkeypatch.setattr(generators, "_fal_url", aio(lambda pid, rel: rel))
    monkeypatch.setattr(generators, "_fal", aio(lambda model, args, pid="", slot="": (sent.update(args) or {"video": {"url": "x"}}, "r1")))
    monkeypatch.setattr(generators, "_download", aio(lambda url, dst, tries=3: subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=720x1280:d=4.6", str(dst)], check=True) and dst))
    monkeypatch.setattr(generators.costs, "fal_call", lambda *a, **k: None)
    background.run(generators.make_scene_clip(pid, projects.sid_at(projects.load(pid), 0)))
    assert sent["prompt"] and "motion_prompt" not in sent          # the direction, under this model's own name
    assert sent["audio_url"] != "audio/v0.mp3"                     # a padded copy was sent…
    assert media.duration(d / sent["audio_url"]) >= 4.0            # …at least 4 s long


def test_a_download_follows_redirects_and_retries_a_server_hiccup(tmp_path, monkeypatch):
    import httpx
    from app.services import background
    seen = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/result.jpg":
            return httpx.Response(302, headers={"Location": "https://cdn.example/real.jpg"})
        if len(seen) == 2:
            return httpx.Response(503, text="busy")           # once: tried again
        return httpx.Response(200, content=b"jpg-bytes")
    fake = httpx.AsyncClient(transport=httpx.MockTransport(answer), follow_redirects=True)
    monkeypatch.setattr(background, "http", lambda: fake)
    monkeypatch.setattr(generators.asyncio, "sleep", aio(lambda s: None))
    out = background.run(generators._download("https://fal.example/result.jpg", tmp_path / "a.jpg"))
    assert out.read_bytes() == b"jpg-bytes" and not (tmp_path / "a.jpg.part").exists()
    assert seen == ["/result.jpg", "/real.jpg", "/result.jpg", "/real.jpg"]
