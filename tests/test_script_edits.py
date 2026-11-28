"""Editing the script keeps what was already paid for."""
from app.services import projects
from tests.test_projects import new_ad

SCRIPT = {"actor_prompt": "", "lines": [{"text": "Asma3 hedhy"}, {"text": "Baggy b 49 DT"}, {"text": "Commandi tawa"}],
          "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "talking", "line": 2}]}


def _made(pid):
    """Pretend every line has a voice and every scene an image and a clip."""
    with projects.edit(pid) as p:
        for i, l in enumerate(p["script"]["lines"]):
            l.update(recording=f"audio/r{i}.webm", converted=f"audio/v{i}.mp3", duration=2.0, st="done")
        for j, s in enumerate(p["script"]["scenes"]):
            s.update(image=f"images/s{j}.jpg", clip=f"clips/s{j}.mp4", st_image="done", st_clip="done")


def test_inserting_a_line_keeps_every_other_voice_image_and_clip(client, user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    _made(ad["id"])
    new = {"actor_prompt": "", "lines": [{"text": "Asma3 hedhy"}, {"text": "Jdid!"}, {"text": "Baggy b 49 DT"}, {"text": "Commandi tawa"}],
           "scenes": [{"type": "talking", "line": 0}, {"type": "talking", "line": 1}, {"type": "broll", "line": 2}, {"type": "talking", "line": 3}]}
    client.put(f"/api/projects/{ad['id']}/script", json=new)
    sc = projects.load(ad["id"])["script"]
    assert [l["converted"] for l in sc["lines"]] == ["audio/v0.mp3", "", "audio/v1.mp3", "audio/v2.mp3"]
    assert [s["clip"] for s in sc["scenes"]] == ["clips/s0.mp4", "", "clips/s1.mp4", "clips/s2.mp4"]


def test_fixing_a_typo_keeps_the_voice_with_a_notice(client, user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    _made(ad["id"])
    fixed = {**SCRIPT, "lines": [{"text": "Asma3 hedhy!"}, {"text": "Baggy b 49 DT"}, {"text": "Commandi tawa"}]}
    client.put(f"/api/projects/{ad['id']}/script", json=fixed)
    l0 = projects.load(ad["id"])["script"]["lines"][0]
    assert l0["text"] == "Asma3 hedhy!" and l0["converted"] == "audio/v0.mp3" and l0["err"]["code"] == "text_changed"
    assert projects.load(ad["id"])["script"]["scenes"][0]["clip"] == "clips/s0.mp4"


def test_moving_scenes_moves_their_images(client, user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    _made(ad["id"])
    swapped = {**SCRIPT, "scenes": [SCRIPT["scenes"][1], SCRIPT["scenes"][0], SCRIPT["scenes"][2]]}
    client.put(f"/api/projects/{ad['id']}/script", json=swapped)
    assert [s["image"] for s in projects.load(ad["id"])["script"]["scenes"]] == ["images/s1.jpg", "images/s0.jpg", "images/s2.jpg"]
