"""The edit: one place for the whole ad, framing that alternates, subtitles, end card."""
from app.services import assemble, credits, jobs, projects
from app.services.errors import AppError
from tests.test_projects import new_ad

SCENES = [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "talking", "line": 2},
          {"type": "talking", "line": 3, "image_prompt": "On a beach"}]


def test_talking_scenes_share_the_first_one_and_cost_nothing():
    script = {"scenes": SCENES}
    assert credits.anchor(SCENES) == 0
    assert credits.shares_anchor(SCENES, 2) and not credits.shares_anchor(SCENES, 3)   # its own picture asked for
    assert [credits.image_price(script, j) for j in range(4)] == [2, 2, 0, 2]


def test_no_scene_starts_before_the_one_that_sets_the_place(client, user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": f"l{i}"} for i in range(4)],
                                                       "scenes": SCENES})
    try:
        jobs.scene_image(ad["id"], 1)
        raise AssertionError("should wait for scene 1")
    except AppError as e:
        assert e.code == "anchor_first" and e.params == {"n": 1}
    assert client.post(f"/api/projects/{ad['id']}/images/all").status_code == 202
    for _ in range(100):
        sc = projects.load(ad["id"])["script"]["scenes"]
        if all(s["image"] for s in sc):
            break
        __import__("time").sleep(0.05)
    sc = projects.load(ad["id"])["script"]["scenes"]
    assert sc[2]["image"] == sc[0]["image"] and sc[1]["image"] != sc[0]["image"] and sc[3]["image"]


def test_talking_scenes_alternate_wide_and_close():
    assert assemble.framings(SCENES) == [1.0, None, assemble.CLOSE_UP, 1.0]


def test_subtitles_are_short_and_keep_prices_whole():
    chunks = assemble.caption_chunks("Baggy wa7dou b 49 DT, to7fa fanneya bikamel ma3na el kalima.", 6.0)
    assert chunks[0][0] == "Baggy wa7dou b 49 DT" and chunks[-1][2] == 6.0
    assert all(len(c[0].split()) <= 5 for c in chunks) and not chunks[-1][0].endswith(".")
