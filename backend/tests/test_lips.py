"""Every talking clip: OmniHuman films it, then Sync 3 redraws the lips on the seller's voice (#95)."""
import subprocess

import pytest

from app.infrastructure import config
from app.repositories import usage
from app.services import background, costs, generators, projects
from app.services.errors import AppError
from tests.aio import aio
from tests.test_projects import new_ad

FILMED, REDONE = "https://fal.example/filmed.mp4", "https://fal.example/redone.mp4"


def clip_of(secs: float, colour: str, dst) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s=720x1280:d={secs}",
                    "-f", "mp4", str(dst)], check=True)


@pytest.fixture
def talking(client, user, monkeypatch):
    """A talking scene ready to film; what is sent to fal is written down, its answers are ours."""
    pid = new_ad(client)["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3"}], "scenes": [{"type": "talking", "line": 0}]})
    d = projects.pdir(pid)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=4.5", str(d / "audio" / "v0.mp3")], check=True)
    (d / "images" / "a.jpg").write_bytes(b"x")
    with projects.edit(pid) as p:
        p["script"]["lines"][0].update(converted="audio/v0.mp3", duration=4.5, st="done")
        p["script"]["scenes"][0]["image"] = "images/a.jpg"
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(costs, "fal_price", lambda m: (0.1, "second", "test"))
    sent = []

    async def fal(model, args, pid="", slot=""):
        sent.append((model, args, slot))
        answer = fal.lips if model == config.FAL_LIPS_MODEL else {"video": {"url": FILMED}}
        if isinstance(answer, Exception):
            raise answer
        return answer, f"r{len(sent)}"
    fal.lips = {"video": {"url": REDONE}}
    monkeypatch.setattr(generators, "_fal", fal)
    monkeypatch.setattr(generators, "_fal_url", aio(lambda pid, rel: f"https://up.example/{rel}"))
    monkeypatch.setattr(generators, "_download", aio(lambda url, dst, tries=3: clip_of(*((5, "red") if url == FILMED else (4.5, "blue")), dst)))
    return pid, projects.sid_at(projects.load(pid), 0), sent, fal


def length(pid: str, rel: str) -> float:
    from app.services import media
    return round(media.duration(projects.pdir(pid) / rel), 1)


def test_the_lips_are_redone_on_the_sellers_voice_and_both_steps_are_counted(talking):
    pid, sid, sent, _ = talking
    rel = background.run(generators.make_scene_clip(pid, sid))
    model, args, slot = sent[1]
    assert model == "fal-ai/sync-lipsync/v3" and slot != sent[0][2]
    assert args == {"video_url": FILMED, "audio_url": "https://up.example/audio/v0.mp3", "sync_mode": "cut_off"}
    assert length(pid, rel) == 4.5                                                     # the redone clip is the scene's
    steps = {r["step"]: r["quantity"] for r in usage.for_ad(pid)}
    assert steps["scene 1 lip sync"] == pytest.approx(5, abs=0.1) and steps["scene 1 lips"] == pytest.approx(4.5, abs=0.1)
    assert [f.name for f in (projects.pdir(pid) / "clips").iterdir()] == [f"{sid}_0.mp4"]          # nothing left behind


@pytest.mark.parametrize("failure", [AppError("provider_error", service="fal.ai"), RuntimeError("no network"), {"video": {}}])
def test_a_failure_of_the_lips_keeps_the_clip_already_paid(talking, failure):
    pid, sid, sent, fal = talking
    fal.lips = failure
    assert length(pid, background.run(generators.make_scene_clip(pid, sid))) == 5.0 and len(sent) == 2


def test_lips_that_take_too_long_are_collected_by_the_next_click(talking):
    """Still being made, and billed: the seller is told to come back, the same request is collected then."""
    pid, sid, _, fal = talking
    fal.lips = AppError("provider_slow", service="fal.ai")
    with pytest.raises(AppError) as e:
        background.run(generators.make_scene_clip(pid, sid))
    assert e.value.code == "provider_slow"


def test_the_second_step_can_be_turned_off(talking, monkeypatch):
    pid, sid, sent, _ = talking
    monkeypatch.setattr(config, "FAL_LIPS_MODEL", "")
    assert length(pid, background.run(generators.make_scene_clip(pid, sid))) == 5.0 and len(sent) == 1
