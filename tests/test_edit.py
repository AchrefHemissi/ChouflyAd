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
    n = credits.config.SCENE_IMAGE_OPTIONS                  # one price per starting picture
    assert [credits.image_price(script, j) for j in range(4)] == [2 * n, 2 * n, 0, 2 * n]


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
    # a close-up moves the face: its band is worked out after the zoom
    top, bottom = assemble.framed((0.13, 0.29), assemble.CLOSE_UP)
    assert top < 0.13 and bottom >= 0.28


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
