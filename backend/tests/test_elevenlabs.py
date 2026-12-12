"""ElevenLabs turns a recording into the AI voice; the call runs on the job loop."""
import subprocess

import httpx

from app.infrastructure import config
from app.services import background, costs, generators, projects
from tests.test_projects import new_ad


def _sound(path, secs):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=f=300:d={secs}", str(path)], check=True)


def test_a_recording_is_sent_to_elevenlabs_and_its_voice_kept(client, user, tmp_path, monkeypatch):
    ad = new_ad(client)
    pid = ad["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3"}],
                                                    "scenes": [{"type": "talking", "line": 0}]})
    d = projects.pdir(pid)
    _sound(d / "audio" / "rec0.wav", 2)
    with projects.edit(pid) as p:
        p["script"]["lines"][0]["recording"] = "audio/rec0.wav"
    _sound(tmp_path / "voice.mp3", 2)
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, content=(tmp_path / "voice.mp3").read_bytes(),
                              headers={"character-cost": "40", "request-id": "el-1"})
    fake = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(background, "http", lambda: fake)
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "ELEVENLABS_API_KEY", "key")

    rel, secs = background.run(generators.convert_voice(pid, projects.sid_of_line(projects.load(pid), 0), "voice-7"))
    req = sent[0]
    assert req.url.path == "/v1/speech-to-speech/voice-7" and req.headers["xi-api-key"] == "key"
    assert b'filename="line.wav"' in req.content and config.ELEVENLABS_STS_MODEL.encode() in req.content
    assert rel == "audio/s1_voice.mp3" and (d / rel).is_file() and 1.5 < secs < 2.5
    assert costs.repo.for_ad(pid)[-1]["request_id"] == "el-1"


def test_voices_carry_their_gender_and_age_for_the_actor_step():
    from app.services import generators
    v = generators._voice({"voice_id": "v1", "name": "Ahmed - deep and warm", "preview_url": "p",
                           "labels": {"gender": "Male", "age": "young", "accent": "arabic"}})
    assert v["name"] == "Ahmed" and v["gender"] == "male" and v["age"] == "young"
    assert generators._voice({"voice_id": "v2", "name": "X"})["gender"] == ""
