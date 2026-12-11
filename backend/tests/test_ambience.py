"""The sound of the place: ElevenLabs SFX v3 (v2 is removed on 2027-03-01), made into a seamless loop by the app."""
import subprocess

import pytest

from app.infrastructure import config
from app.services import background, generators, media


def noise(path, secs):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=color=brown:d={secs}",
                    "-ac", "2", "-f", "mp3", str(path)], check=True)
    return path


def test_a_loop_is_the_fade_shorter_and_its_end_flows_into_its_start(tmp_path):
    src = noise(tmp_path / "s.part", 22)                 # the name ElevenLabs' answer is saved under
    out = media.make_loop(src, src, fade=2.0)
    assert abs(media.duration(out) - 20.0) < 0.15
    assert not media.silences(out, "-50dB", 0.05)            # no gap or drop where it repeats


def test_v3_is_asked_without_loop_and_the_app_loops_it(monkeypatch, tmp_path):
    sent = {}
    sample = noise(tmp_path / "eleven.mp3", 22).read_bytes()

    class Answer:
        status_code, headers, content = 200, {}, sample

    class Client:
        async def post(self, url, headers, json, timeout):
            sent.update(json)
            return Answer()

    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(config, "MEDIA_DIR", tmp_path)
    monkeypatch.setattr(background, "http", lambda: Client())
    monkeypatch.setattr(generators.costs, "elevenlabs_call", lambda *a, **k: None)
    out = background.run(generators.ambience("ad", "street"))
    assert sent["model_id"] == "eleven_text_to_sound_v3" and "loop" not in sent
    assert out and abs(media.duration(out) - (generators.AMBIENCE_SECS - 2)) < 0.15


@pytest.mark.parametrize("model,asks_loop", [("eleven_text_to_sound_v2", True), ("eleven_text_to_sound_v3", False)])
def test_only_v2_is_asked_to_loop(monkeypatch, tmp_path, model, asks_loop):
    sent = {}
    sample = noise(tmp_path / "e.mp3", 22).read_bytes()

    class Answer:
        status_code, headers, content = 200, {}, sample

    class Client:
        async def post(self, url, headers, json, timeout):
            sent.update(json)
            return Answer()

    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(config, "MEDIA_DIR", tmp_path)
    monkeypatch.setattr(config, "AMBIENCE_MODEL", model)
    monkeypatch.setattr(background, "http", lambda: Client())
    monkeypatch.setattr(generators.costs, "elevenlabs_call", lambda *a, **k: None)
    background.run(generators.ambience("ad", "beach"))
    assert ("loop" in sent) is asks_loop
