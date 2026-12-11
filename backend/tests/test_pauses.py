"""Long pauses inside a recording are shortened before the voice is converted: no dead air in the ad, fewer seconds
paid to ElevenLabs and the talking model, the words untouched."""
import subprocess

from app.infrastructure import config
from app.services import media, projects
from tests.test_projects import new_ad
from tests.waiting import wait_until


def recording(path, *parts):
    """A test recording: ("tone", seconds) and ("pause", seconds), in order."""
    args, k = [], 0
    for kind, secs in parts:
        src = f"sine=f={300 + 100 * k}:d={secs}" if kind == "tone" else f"anullsrc=r=44100:cl=mono:d={secs}"
        args += ["-f", "lavfi", "-i", src]
        k += 1
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args, "-filter_complex",
                    "".join(f"[{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,aresample=44100",
                    "-ac", "1", str(path)], check=True)
    return path


def converted(pid):
    """Waits for line 1's voice to be converted, and returns the line."""
    def done():
        line = projects.load(pid)["script"]["lines"][0]
        return line if line["converted"] else None
    return wait_until(done, "the voice converted")


def test_which_parts_of_the_pauses_are_removed():
    pauses = [(1.0, 2.2), (3.2, 3.5)]
    assert media.pause_cuts(pauses, 0.4, 0.25) == [(1.125, 2.075)]     # the long one, keeping 0.125 s each side
    assert media.pause_cuts(pauses, 0, 0.25) == []                      # 0: off
    assert media.pause_cuts(pauses, 0.4, 1.0) == [(1.2, 2.0)]           # never keeps more than the limit


def test_long_pauses_become_short_and_the_sound_is_untouched(tmp_path):
    src = recording(tmp_path / "rec.wav", ("tone", 1), ("pause", 1.2), ("tone", 1), ("pause", 0.3), ("tone", 0.5))
    out = media.shorten_pauses(src, tmp_path / "tight.wav", 0.4, 0.25)
    assert abs(media.duration(out) - 3.05) < 0.08                       # 4 s → 1 + 0.25 + 1 + 0.3 + 0.5
    gaps = [round(b - a, 2) for a, b in media.silences(out)]
    assert len(gaps) == 2 and gaps[0] < 0.32 and abs(gaps[1] - 0.3) < 0.05   # the short pause is left alone
    assert abs(media.loudness(out) - media.loudness(src)) < 0.5


def test_a_recording_without_long_pauses_is_left_as_it_is(tmp_path):
    src = recording(tmp_path / "rec.wav", ("tone", 1), ("pause", 0.3), ("tone", 1))
    out = media.shorten_pauses(src, tmp_path / "same.wav", 0.4, 0.25)
    assert abs(media.duration(out) - media.duration(src)) < 0.02


def test_the_converted_voice_has_no_dead_air(client, user, tmp_path):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "Ya jme3a chouf hedha"}],
               "scenes": [{"type": "talking", "line": 0}]})
    client.post("/api/account/consent", json={"kind": "voice"})
    rec = recording(tmp_path / "line.wav", ("tone", 1), ("pause", 1.5), ("tone", 1))      # a 1.5 s hesitation
    client.post(f"/api/projects/{ad['id']}/lines/0/recording", files={"audio": ("l.wav", rec.read_bytes(), "audio/wav")})
    assert client.post(f"/api/projects/{ad['id']}/lines/0/convert").status_code == 202
    line = converted(ad["id"])
    assert line["duration"] < 2.6                          # 3.5 s recorded, about 2.25 s of it is kept


def test_it_can_be_turned_off(client, user, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOICE_MAX_PAUSE", 0.0)
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "Ya jme3a chouf hedha"}],
               "scenes": [{"type": "talking", "line": 0}]})
    client.post("/api/account/consent", json={"kind": "voice"})
    rec = recording(tmp_path / "line.wav", ("tone", 1), ("pause", 1.5), ("tone", 1))
    client.post(f"/api/projects/{ad['id']}/lines/0/recording", files={"audio": ("l.wav", rec.read_bytes(), "audio/wav")})
    client.post(f"/api/projects/{ad['id']}/lines/0/convert")
    line = converted(ad["id"])
    assert line["duration"] > 3.3


def test_the_final_ad_has_no_dead_air_between_or_around_the_lines(client, user, tmp_path):
    """A whole ad in test mode, from recordings with air around the words, then the silences measured in the video."""
    ad = new_ad(client)
    pid = ad["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "Ya jme3a chouf hedha"},
               {"text": "Commandi tawa"}], "scenes": [{"type": "talking", "line": 0}, {"type": "talking", "line": 1}]})
    client.post("/api/account/consent", json={"kind": "voice"})
    for i in range(2):     # half a second of silence before and after each recording, as people record
        rec = recording(tmp_path / f"l{i}.wav", ("pause", 0.5), ("tone", 1.5), ("pause", 0.5))
        client.post(f"/api/projects/{pid}/lines/{i}/recording", files={"audio": ("l.wav", rec.read_bytes(), "audio/wav")})
        client.post(f"/api/projects/{pid}/lines/{i}/convert")
        wait_until(lambda: projects.load(pid)["script"]["lines"][i]["converted"], f"line {i + 1} converted")
    client.post(f"/api/projects/{pid}/actor")
    wait_until(lambda: projects.load(pid)["actor"]["image"], "the actor")
    client.post(f"/api/projects/{pid}/images/all")
    wait_until(lambda: all(s["image"] for s in projects.load(pid)["script"]["scenes"]), "the pictures")
    client.post(f"/api/projects/{pid}/clips/all")
    wait_until(lambda: all(s["clip"] for s in projects.load(pid)["script"]["scenes"]), "the clips")
    assert client.post(f"/api/projects/{pid}/final").status_code == 202
    def built():
        f = projects.load(pid)["final"]
        return f if f.get("st") in ("done", "error") else None
    final = wait_until(built, "the final video")
    assert final["st"] == "done", final
    video = projects.pdir(pid) / final["video"]
    total = media.duration(video)
    gaps = media.silences(video, "-40dB", 0.1)
    start = [b for a, b in gaps if a < 0.05]
    middle = [b - a for a, b in gaps if 0.05 <= a and b < total - 0.05]
    end = [b - a for a, b in gaps if b >= total - 0.05]
    assert not start or start[0] < 0.15, gaps                           # the hook starts at once
    assert middle and all(g < 0.35 for g in middle), gaps                # the join: about 0.24 s, not 0.44
    assert end and end[0] < config.END_CARD_SECS + 0.35, gaps            # the end card: short
