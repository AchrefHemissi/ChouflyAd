"""Product shots show a strength of the product (#100): found in its photos, chosen in the scenario, filmed by the move
the director picks, between two images cut from the scene's own picture."""
import json

import pytest
from PIL import Image

from app.infrastructure import config
from app.services import assistant, background, crew, generators, llm, media, projects, prompts
from tests.aio import aio
from tests.test_crew import a_shot, ai, direct, the_ad  # noqa: F401  (ai: the crew's AIs, played by the test)
from tests.test_prompt_builder import _jpeg

LINE = {"what": "the grey line", "begins": "the thigh", "ends": "the hem"}


def product_shot(client, ai, **more):  # noqa: F811
    """What the crew gives for the ad's first product shot, with nothing chosen by hand."""
    pid, scenes = the_ad(client)
    for s in scenes:
        s["framing"] = s["camera"] = ""
    ai.shots = {2: a_shot(2, **{"move": "follow", "detail": LINE, "framing": "close", "camera": "slow pan", **more})}
    return direct(pid, scenes, "s2")


def test_the_director_sees_the_strengths_and_the_whole_product_is_in_the_picture(client, user, ai):  # noqa: F811
    en = product_shot(client, ai)
    assert ai.asked["director"][0]["scenes"][1]["product_seen"]["strengths"] == [LINE]
    assert (en["move"], en["detail"], en["framing"]) == ("follow", LINE, "product")
    pic = prompts.picture(en, False, ground=prompts.ground(en))
    assert prompts.SHOT["product"] in pic and prompts._NEAR in pic
    assert ai.asked["cameraman"][0]["shot"]["move"] == "follow"


@pytest.mark.parametrize("more,hand,move", [({}, {"camera": "slow pan"}, "none"), ({}, {"framing": "close"}, "none"),      # the seller's choice wins
                                            ({"detail": {"what": " ", "begins": "", "ends": ""}}, {}, "none"),
                                            ({"move": "action"}, {}, "action"), ({"move": "spin"}, {}, "none")])
def test_a_glide_needs_something_to_show_and_no_other_wish(more, hand, move):
    assert crew._clean_shot({"kind": "broll", **hand}, a_shot(1, **{"move": "reveal", "detail": LINE, **more}))["move"] == move
    assert crew._clean_shot({"kind": "talking"}, a_shot(1, move="reveal", detail=LINE))["move"] == "none"


@pytest.fixture
def film(client, user, monkeypatch):
    """Films a product shot and says what the video model was sent."""
    pid, _ = the_ad(client)
    d = projects.pdir(pid)
    Image.linear_gradient("L").resize((1530, 2720)).save(d / "images" / "s2_0.jpg")
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "Asma3"}], "scenes": [{"type": "broll", "line": 0}]})
    with projects.edit(pid) as p:
        p["script"]["scenes"][0].update(image="images/s2_0.jpg", st_image="done")
    monkeypatch.setattr(config, "MOCK_MODE", False)
    sent = []

    async def fal(model, args, pid="", slot=""):
        sent.append(args)
        return {"video": {"url": "x"}}, "r"
    monkeypatch.setattr(generators, "_fal", fal)
    monkeypatch.setattr(generators, "_fal_url", aio(lambda pid, rel: rel))
    monkeypatch.setattr(generators, "_download", aio(lambda url, dst, tries=3: dst.write_bytes(b"x")))
    monkeypatch.setattr(generators.costs, "fal_call", lambda *a, **k: None)

    def go(move, spot):
        async def directed(pid, sid, scenes):
            return {**scenes[0], "picture": "P", "video": "It glides", "move": move, "detail": LINE, "framing": "product", "camera": "static"}

        async def found(pid, picture, detail):
            if isinstance(spot, Exception):
                raise spot
            return spot
        monkeypatch.setattr(crew, "direct", directed)
        monkeypatch.setattr(crew, "find_detail", found)
        background.run(generators.make_scene_clip(pid, projects.sid_at(projects.load(pid), 0)))
        return sent[-1]
    go.folder = d
    return go


SPOT = {"begin": (0.2, 0.5), "end": (0.36, 0.87)}


def test_each_move_goes_from_one_image_to_another_cut_from_the_checked_picture(film):
    whole = "images/s2_0.jpg"
    follow, reveal, approach = (film(m, SPOT) for m in ("follow", "reveal", "approach"))
    assert whole not in (follow["image_url"], follow["tail_image_url"]) and follow["image_url"] != follow["tail_image_url"]
    assert reveal["tail_image_url"] == whole == approach["image_url"] and reveal["image_url"] == approach["tail_image_url"]
    with Image.open(film.folder / follow["image_url"]) as a, Image.open(film.folder / follow["tail_image_url"]) as b:
        assert a.size == b.size and a.size[0] == 1080 and abs(a.size[1] - 1920) <= 1
        assert a.convert("L").getpixel((500, 900)) < b.convert("L").getpixel((500, 900))      # lower in the picture: further down the product
    assert follow["prompt"].startswith("It glides.") and "no cut" in follow["prompt"] and "Camera:" not in follow["prompt"]
    assert film("follow", SPOT) == follow                                            # asked again: the same request, not paid twice
    small = film("follow", {"begin": (0.5, 0.5), "end": (0.52, 0.53)})
    assert small["tail_image_url"] == whole                                          # nothing to follow: revealed


@pytest.mark.parametrize("move,spot", [("action", SPOT), ("none", SPOT), ("reveal", None), ("follow", RuntimeError("no network"))])
def test_without_a_glide_it_is_still_a_product_shot(film, move, spot):
    sent = film(move, spot)
    assert sent["image_url"] == "images/s2_0.jpg" and "tail_image_url" not in sent and "It glides" in sent["prompt"]


def test_a_video_model_that_takes_no_last_image_is_not_sent_one(film, monkeypatch):
    for q in config.TIERS:
        monkeypatch.setitem(config.TIERS[q], "video", "fal-ai/kling-video/v2.5-turbo/standard/image-to-video")
    assert "tail_image_url" not in film("reveal", SPOT)
    for q in config.TIERS:
        monkeypatch.setitem(config.TIERS[q], "video", "fal-ai/kling-video/v3/standard/image-to-video")
    sent = film("reveal", SPOT)
    assert sent["end_image_url"] == "images/s2_0.jpg" and sent["start_image_url"].startswith("images/cut_")


def test_a_close_up_never_leaves_the_picture(tmp_path):
    Image.new("RGB", (1000, 1778), "red").save(tmp_path / "a.jpg")
    for x, y in ((0, 0), (1, 1), (0.5, 0.5)):
        assert media.close_up(tmp_path / "a.jpg", tmp_path / "b.jpg", x, y)
        with Image.open(tmp_path / "b.jpg") as im:
            assert im.size == (1080, 1920) and min(im.getpixel((5, 5))[0], im.getpixel((1070, 1910))[0]) > 240


def test_the_detail_is_looked_for_once_and_a_doubt_is_a_no(client, user, ai):  # noqa: F811
    pid, _ = the_ad(client)

    def look(f="images/place_13.jpg"):
        return background.run(crew.find_detail(pid, f, LINE))
    assert look() == look() == {"begin": (0.2, 0.5), "end": (0.36, 0.87)} and len(ai.asked["detail"]) == 1
    good = ai.spot
    for bad in ({**good, "seen": False}, {**good, "end_y": 1.4}):
        ai.spot = bad
        prompts._cache.clear()
        prompts._saved_file(pid).unlink(missing_ok=True)
        assert look() is None
    ai.down = {"detail"}
    assert look("images/place_18.jpg") is None


def test_the_photos_are_looked_at_as_soon_as_they_arrive(client, user, ai):  # noqa: F811
    from tests.waiting import wait_until
    pid, _ = the_ad(client)
    n = len(ai.asked["product"])
    assert client.post(f"/api/projects/{pid}/photos", files=[("photos", ("p.jpg", _jpeg(), "image/jpeg"))]).status_code == 200
    wait_until(lambda: len(ai.asked["product"]) == n + 1, "the look at the photos")
    photos = projects.load(pid)["photos"]
    assert background.run(crew.strengths(pid, photos)) == ["the grey line"] and len(ai.asked["product"]) == n + 1


def test_copilot_writes_its_scenarios_knowing_the_strengths(client, user, ai, monkeypatch):  # noqa: F811
    pid, _ = the_ad(client)
    with projects.edit(pid) as p:
        p["photos"] = ["uploads/a.jpeg"]
    seen = {}

    def chat(system, text, *a, **k):
        seen.update(system=system, text=text)
        return json.dumps({"reply": "Behi", "chips": [], "changes": [], "offer": None}), {}, "r"
    monkeypatch.setattr(llm, "chat", chat)
    p, data = projects.load(pid), {"messages": [{"role": "user", "text": "yalla"}], "confirmed": [], "cast": {}}
    none = {"brands": {}, "hd": False, "actors": [], "places": []}
    monkeypatch.setattr(assistant, "stage", lambda *a: "scenes")
    assistant._think(p, data, none, "fr")
    assert '"product_strengths": ["the grey line"]' in seen["text"] and "WHICH strength" in seen["system"]
    monkeypatch.setattr(assistant, "stage", lambda *a: "cards")                       # not needed yet: not waited for
    assistant._think(p, data, none, "fr")
    assert "product_strengths" not in seen["text"]
