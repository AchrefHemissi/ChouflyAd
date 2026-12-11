"""One take for the whole script: cut at the pauses, joined back with no gap."""
from app.services.generators import split_points
from tests.waiting import wait_until


def test_cuts_land_in_the_middle_of_the_nearest_pauses():
    # three sentences of 2 s, 3 s and 1.5 s with pauses of 0.5 s and 0.6 s between them
    pauses = [(2.12, 2.62), (5.62, 6.22)]
    cuts = split_points(7.84, pauses, ["Asma3 hedhy w 9oli", "Baggy wa7dou b 49dt w compression b 39dt", "Commandi tawa"])
    assert cuts == [2.37, 5.92]


def test_a_short_breath_inside_a_sentence_loses_to_the_real_pause():
    pauses = [(1.0, 1.2), (2.1, 2.7)]          # a breath at 1.1 s, the sentence ends at 2.4 s
    assert split_points(5.0, pauses, ["aaaa aaaa", "bbbb bbbb bbbb"]) == [2.4]


def test_no_pause_near_means_a_cut_at_the_estimate():
    assert split_points(10.0, [], ["aaaa", "aaaa"]) == [5.0]
    assert split_points(4.0, [(0.1, 0.3)], ["one"]) == []


def test_every_line_gets_a_piece_even_with_few_pauses():
    cuts = split_points(6.0, [(2.9, 3.1)], ["a", "b", "c", "d"])
    assert len(cuts) == 3 and cuts == sorted(cuts) and cuts[0] >= 0.4 and cuts[-1] <= 5.6


def test_join_keeps_the_ad_length(tmp_path):
    from pathlib import Path
    from app.services import assemble
    cmd = assemble.join_command([Path("a.mov"), Path("b.mov"), Path("c.mov")], [2.4, 3.6, 2.0],
                                tmp_path / "o.mp4", Path("m.mp3"), None, fades=[0.0, 0.35])
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "xfade" not in graph.split("[x1]")[0] + "[x1]"             # a clean cut between scenes 1 and 2
    assert "offset=6.000" in graph                                   # the fade into the last one starts on time
    assert "concat=n=3:v=0:a=1[voice]" in graph and "atrim=duration=8.000" in graph


def test_take_upload_fills_every_line(client, user, tmp_path):
    from tests.test_projects import new_ad
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3 hedhy"}, {"text": "Commandi tawa"}],
               "scenes": [{"type": "talking", "line": 0}, {"type": "talking", "line": 1}]})
    client.post("/api/account/consent", json={"kind": "voice"})
    import subprocess
    wav = tmp_path / "take.wav"      # two "sentences" with a pause between them
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=1.5", "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=mono:d=0.6", "-f", "lavfi", "-i", "sine=f=400:d=1.5",
                    "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1", str(wav)], check=True)
    take = wav.read_bytes()
    r = client.post(f"/api/projects/{ad['id']}/take", files={"audio": ("take.wav", take, "audio/wav")})
    assert r.status_code == 200, r.text
    lines = r.json()["script"]["lines"]
    assert r.json()["take_new"] and not any(l["converted"] for l in lines)   # nothing paid before the person confirms
    assert client.post(f"/api/projects/{ad['id']}/take/convert").status_code == 202
    def finished():
        lines = client.get(f"/api/projects/{ad['id']}").json()["script"]["lines"]
        return lines if all(l["st"] in ("done", "error") for l in lines) else None
    lines = wait_until(finished, "every line converted")
    assert all(l["st"] == "done" and l["converted"] and l["duration"] > 0.4 for l in lines), lines


def test_voice_is_priced_by_length_and_long_files_are_refused(client, user, tmp_path):
    import subprocess
    from app.services import credits
    from tests.test_projects import new_ad
    assert credits.voice_price(3) == 1 and credits.voice_price(10) == 1 and credits.voice_price(25) == 3
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "a"}],
               "scenes": [{"type": "talking", "line": 0}]})
    client.post("/api/account/consent", json={"kind": "voice"})
    long = tmp_path / "long.wav"     # 40 s: longer than one line may be
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=40", str(long)], check=True)
    r = client.post(f"/api/projects/{ad['id']}/lines/0/recording", files={"audio": ("l.wav", long.read_bytes(), "audio/wav")})
    assert r.json()["script"]["lines"][0]["rec_secs"] == 40.0
    before = credits.status(user["id"])
    r = client.post(f"/api/projects/{ad['id']}/lines/0/convert")
    assert r.status_code == 400 and r.json()["detail"] == "recording_too_long"
    assert credits.status(user["id"]) == before                  # nothing set aside, nothing sent
