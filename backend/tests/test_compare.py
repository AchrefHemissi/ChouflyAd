"""The lip-sync comparison: same scene to every model, one side-by-side video; nothing real is sent here."""
import subprocess

import pytest

from app.infrastructure import config
from app.presentation import cli
from app.services import compare, generators, projects
from tests.aio import aio
from tests.test_projects import new_ad


@pytest.fixture
def ready_ad(client, user, tmp_path):
    ad = new_ad(client)
    pid = ad["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3 hedhy"}, {"text": "Commandi tawa"}],
                                                   "scenes": [{"type": "talking", "line": 0}, {"type": "talking", "line": 1}]})
    d = projects.pdir(pid)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=540x960", "-frames:v", "1",
                    str(d / "images" / "a.jpg")], check=True)
    for i, secs in enumerate((2.5, 3.0)):    # under 4 s each: the test voice takes the next line too
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=f=300:d={secs}",
                        str(d / "audio" / f"v{i}.mp3")], check=True)
    with projects.edit(pid) as p:
        for i, secs in enumerate((2.5, 3.0)):
            p["script"]["lines"][i].update(converted=f"audio/v{i}.mp3", duration=secs, st="done")
        p["script"]["scenes"][0]["image"] = "images/a.jpg"
    return pid


def test_every_model_gets_the_same_picture_and_voice(ready_ad, monkeypatch):
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "FAL_KEY", "test")
    monkeypatch.setattr(generators, "_fal_url", aio(lambda pid, rel: f"https://fal.example/{rel}"))
    sent, billed = [], []

    def fake_fal(model, args, pid="", slot=""):
        sent.append((model, args))
        return {"video": {"url": "x"}}, f"req-{len(sent)}"
    monkeypatch.setattr(generators, "_fal", aio(fake_fal))
    monkeypatch.setattr(generators, "_download", aio(lambda url, dst, tries=3: subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=720x1280:d=5.5", "-r", "30", str(dst)],
        check=True) and dst))
    monkeypatch.setattr(compare.costs, "fal_call", lambda *a, **k: billed.append(a[1]))
    r = compare.run(ready_ad)
    assert len(sent) == len(compare.MODELS) and all(f for _, f, _ in r["results"])
    assert {a["image_url"] for _, a in sent} == {"https://fal.example/images/a.jpg"}
    assert {a["audio_url"] for _, a in sent} == {"https://fal.example/compare/voice.mp3"}
    assert 4.0 <= r["secs"] <= 8.0                         # the two short lines together
    assert ("fal-ai/bytedance/omnihuman/v1.5", "720p") in [(m, a.get("resolution")) for m, a in sent]
    assert any("motion_prompt" in a for _, a in sent)        # HeyGen's own name for the acting direction
    wan = next(a for m, a in sent if "wan" in m)
    assert wan["duration"] >= r["secs"] and wan["enable_prompt_expansion"] is False     # the whole voice, our words
    assert len({a.get("prompt") or a.get("motion_prompt") for _, a in sent}) == 1         # the same direction for all
    assert len(billed) == len(compare.MODELS) and r["video"].exists()


def test_the_command_says_what_it_will_cost_and_sends_nothing_without_yes(ready_ad, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "no")
    monkeypatch.setattr(compare, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not run")))
    assert cli.main(["compare-lipsync", "--ad", ready_ad]) == 0
    out = capsys.readouterr().out
    assert "OmniHuman v2" in out and "total" in out and "Nothing sent." in out
