"""The edit: one place for the whole ad, framing that alternates, subtitles, end card."""
from app.services import assemble, credits, jobs, projects
from app.services.errors import AppError
from tests.test_projects import new_ad
from tests.waiting import wait_until

SCENES = [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "talking", "line": 2},
          {"type": "talking", "line": 3, "image_prompt": "On a beach"}]


def test_talking_scenes_share_the_first_one_and_cost_nothing():
    script = {"scenes": SCENES}
    assert credits.anchor(SCENES) == 0
    assert credits.shares_anchor(SCENES, 2) and not credits.shares_anchor(SCENES, 3)   # its own picture asked for
    n = credits.config.SCENE_IMAGE_OPTIONS * credits.config.CREDITS_PER_SCENE_IMAGE   # one price per starting picture
    assert [credits.image_price(script, j) for j in range(4)] == [n, n, 0, n]


def test_no_scene_starts_before_the_one_that_sets_the_place(client, user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": f"l{i}"} for i in range(4)],
                                                       "scenes": SCENES})
    try:
        jobs.scene_image(ad["id"], 0)
        raise AssertionError("should wait for the actor")
    except AppError as e:
        assert e.code == "actor_first"            # #50: a picture shows the actor: chosen first
    r = client.post(f"/api/projects/{ad['id']}/images/all")
    assert r.status_code == 400 and r.json()["detail"] == "actor_first"
    client.post(f"/api/projects/{ad['id']}/actor")
    wait_until(lambda: projects.load(ad["id"])["actor"]["image"], "the actor")
    try:
        jobs.scene_image(ad["id"], 1)
        raise AssertionError("should wait for scene 1")
    except AppError as e:
        assert e.code == "anchor_first" and e.params == {"n": 1}
    assert client.post(f"/api/projects/{ad['id']}/images/all").status_code == 202
    # scene 2 is a product shot after a talking scene: its picture comes later, from the end of scene 1's video
    wait_until(lambda: all(projects.load(ad["id"])["script"]["scenes"][j]["image"] for j in (0, 2, 3)),
               "the pictures of scenes 1, 3 and 4")
    sc = projects.load(ad["id"])["script"]["scenes"]
    assert sc[2]["image"] == sc[0]["image"] and sc[1]["image"] != sc[0]["image"] and sc[3]["image"]


def test_no_scene_is_zoomed_in():
    assert assemble.framings(SCENES) == [None, None, None, None]     # clips are shown as the model made them


def test_subtitles_are_short_and_keep_prices_whole():
    chunks = assemble.caption_chunks("Baggy wa7dou b 49 DT, to7fa fanneya bikamel ma3na el kalima.", 6.0)
    assert chunks[0][0] == "Baggy wa7dou b 49 DT" and chunks[-1][2] == 6.0
    assert all(len(c[0].split()) <= 5 for c in chunks) and not chunks[-1][0].endswith(".")


def test_labels_and_subtitles_never_cover_the_face():
    # the face high in the frame (as in the talking scenes): the label goes under the chin
    label, caption = assemble.places((0.09, 0.30), talking=True)
    assert label >= 0.30 and label + assemble.LABEL_H < caption
    # no face (a product shot): the label stays at the top
    assert assemble.places(None, talking=False) == (0.10, assemble.CAPTION_Y)
    # a face low in the frame (sitting on a bench): the top is free
    assert assemble.places((0.25, 0.36), talking=True)[0] == 0.10
    # a face reaching the subtitle line: subtitles go lower
    assert assemble.places((0.50, 0.70), talking=True)[1] == assemble.CAPTION_LOW


def test_the_label_never_sits_on_the_subtitles_or_the_face():
    """Every face position, every kind of scene: the price label and the subtitles never touch,
    and wherever the frame leaves room, neither touches the face."""
    over = lambda a, b: a[0] < b[1] and b[0] < a[1]
    for talking in (True, False):
        for top in [x / 100 for x in range(0, 80, 2)]:
            for size in (0.10, 0.16, 0.24):
                face = (top, min(1.0, top + size))
                label_y, cap_y = assemble.places(face, talking)
                label = (label_y, label_y + assemble.LABEL_H)
                cap = (cap_y, cap_y + assemble.CAPTION_H)
                assert not over(label, cap), (face, label, cap)
                assert label[0] >= assemble.TOP_SAFE - 1e-9 and cap[1] <= assemble.BOTTOM_SAFE + 1e-9
                # the usual faces (in the upper two thirds, a normal size) are always left clear
                if face[1] <= 0.62:
                    assert not over(label, face) and not over(cap, face), (face, label, cap)
