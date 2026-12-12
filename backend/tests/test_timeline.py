"""The ad stored as a timeline (decision 009): old ads upgrade without losing anything, scenes keep their ids,
and moving, deleting and splitting a scene follow the decision's table."""
import copy

import pytest

from app.repositories import projects as repo
from app.services import projects, timeline as T
from tests.test_projects import new_ad


def old_ad() -> dict:
    """An ad saved before the timeline (shape 1), with most of what older ads hold."""
    return {
        "id": "ad-old", "owner_id": 1, "name": "Hares · Pack Hares", "name_auto": True, "created": 1795880449.05,
        "brand": "Hares", "brand_id": 1, "info": "Pack Hares: baggy 49 DT", "photos": ["uploads/a.jpeg", "uploads/b.jpeg"],
        "voice_id": "v1", "quality": "hd", "captions": True, "end_card": True, "format": "auto", "ambience": True,
        "place_skip": True, "music": "audio/song.mp3", "watermark": True,
        "actor": {"image": "images/actor_16.jpg", "st": "done", "err": "", "from_actor": 1, "options": []},
        "place": {"image": "images/place_13.jpg", "options": [], "st": "done", "err": "", "description": "street"},
        "places": [{"image": "images/place_13.jpg", "description": "street", "from_place": 1, "name": ""},
                   {"image": "images/place_18.jpg", "description": "Tunisian gym", "from_place": 2, "name": "Gym"}],
        "script_st": "done", "script_err": "",
        "script": {
            "actor_prompt": "young man, 25",
            "sheet": {"wardrobe": "black tee", "place": "", "light": "soft daylight", "ambience": "gym"},
            "lines": [
                {"text": "Asma3 hedhy", "recording": "audio/line0_rec.webm", "converted": "audio/line0_voice.mp3",
                 "duration": 4.94, "st": "done", "err": "", "rec_secs": 5.1, "gain": {"of": "audio/line0_voice.mp3", "db": 2.5}},
                {"text": "Baggy b 49 DT", "recording": "", "converted": "", "duration": 0.0, "st": "idle", "err": ""},
            ],
            "scenes": [
                {"type": "talking", "line": 0, "image_prompt": "hands on hips", "motion_prompt": "points at the baggy",
                 "overlay": "", "cue": "", "duration": 3, "meaning": "Listen", "emotion": "excited", "shot": "medium",
                 "camera": "static", "setting": "", "place": 1, "subtitles": True, "cast": None,
                 "image": "images/scene0_1.jpg", "options": ["images/scene0_0.jpg", "images/scene0_1.jpg"],
                 "clip": "", "st_image": "done", "st_clip": "error", "err": {"code": "provider_down", "params": {}},
                 "made_from": {"actor": 1, "place": 2}, "face": {"of": "images/scene0_1.jpg", "band": [0.1, 0.4]}},
                {"type": "broll", "line": 1, "image_prompt": "Close-up of the side piping", "motion_prompt": "slow push-in",
                 "overlay": "Baggy 49 DT", "cue": "49", "duration": 5, "meaning": "", "emotion": "", "shot": "close",
                 "camera": "slow push-in", "setting": "by the window", "place": None, "subtitles": False,
                 "cast": {"image": "images/cast1_0.jpg", "from_actor": 7},
                 "image": "images/scene1_0.jpg", "options": [], "clip": "clips/scene1_0.mp4",
                 "st_image": "done", "st_clip": "done", "err": ""},
                {"type": "broll", "line": None, "image_prompt": "", "motion_prompt": "", "overlay": "", "cue": "",
                 "duration": 3, "meaning": "", "emotion": "", "shot": "", "camera": "", "setting": "", "place": None,
                 "subtitles": True, "image": "", "options": [], "clip": "", "st_image": "idle", "st_clip": "idle", "err": ""},
            ],
        },
        "take": "", "take_new": False, "take_secs": 0,
        "final": {"video": "out/ad_3.mp4", "st": "done", "err": "", "of": "abc"},
        "costs": [], "fal_urls": {"uploads/a.jpeg": "https://fal/x"},
        "pending": {"scene0_clip": {"rid": "r1"}, "scene1_image": {"rid": "r2"}, "actor": {"rid": "r3"}},
    }


def without_dropped(p: dict) -> dict:
    """What the upgrade keeps on purpose: everything but the planner's notes and the sheet's light."""
    p = copy.deepcopy(p)
    p["script"]["sheet"].pop("light")
    for s in p["script"]["scenes"]:
        s.pop("meaning")
    return p


def contains(big, small, path="") -> None:
    """Every value of `small` is in `big` (`big` may hold more)."""
    if isinstance(small, dict):
        for k, v in small.items():
            assert k in big, f"{path}.{k} lost"
            contains(big[k], v, f"{path}.{k}")
    elif isinstance(small, list):
        assert len(big) == len(small), f"{path}: {big} != {small}"
        for k, (a, b) in enumerate(zip(big, small)):
            contains(a, b, f"{path}[{k}]")
    else:
        assert big == small or (not big and not small), f"{path}: {big!r} != {small!r}"


def test_an_old_ad_upgrades_without_losing_anything():
    old = old_ad()
    t = T.upgrade(old)
    assert t["shape"] == 2 and old.get("shape") is None          # the old record isn't changed
    expected = without_dropped(old)
    expected.pop("pending")                                      # renamed by scene id (next test)
    contains(T.classic(t), expected)
    assert t["v1"]["script"] == old["script"]                    # kept as it was until the editor ships
    assert T.from_classic(t, T.classic(t)) == t                  # reading and writing back changes nothing
    assert T.upgrade(t) == t


def test_the_upgrade_follows_decision_009():
    t = T.upgrade(old_ad())
    s1, s2, s3 = t["scenes"]
    assert [s["id"] for s in t["scenes"]] == ["s1", "s2", "s3"] and t["last_id"] == 3
    assert t["ad"] == {"photos": ["uploads/a.jpeg", "uploads/b.jpeg"], "brand": "Hares", "brand_id": 1,
                       "info": "Pack Hares: baggy 49 DT", "offer": "", "format": "auto", "story": ""}
    assert t["settings"]["voice_id"] == "v1" and t["settings"]["quality"] == "hd"
    a1, a2 = t["cast"]["actors"]
    assert a1["id"] == "a1" and a1["from_actor"] == 1 and a1["description"] == "young man, 25"
    assert a2 == {"id": "a2", "from_actor": 7, "image": "images/cast1_0.jpg"}
    assert [p["id"] for p in t["cast"]["places"]] == ["p1", "p2"]
    # each scene holds its own layers: the sheet in every scene, the planner's choices in their layer
    assert s1["kind"] == "talking" and s1["shot"] == {"framing": "medium", "camera": "static"}
    assert s1["layers"]["actor"] == {"actor": "a1", "wearing": "black tee"}
    assert s1["layers"]["place"] == {"place": "p2", "spot": ""}
    assert s1["layers"]["action"] == {"pose": "hands on hips", "text": "points at the baggy", "mood": "excited", "chips": []}
    assert s1["layers"]["speech"] == {"text": "Asma3 hedhy", "recording": "audio/line0_rec.webm"}
    assert s1["layers"]["sound"] == {"ambience": "gym"} and s1["layers"]["music"] == {"file": "audio/song.mp3"}
    assert "product" not in s1["layers"] and "text" not in s1["layers"]
    assert s2["layers"]["actor"]["actor"] == "a2" and s2["layers"]["place"] == {"place": "p1", "spot": "by the window"}
    assert s2["layers"]["product"] == {"photos": [], "detail": "Close-up of the side piping"}
    assert s2["layers"]["text"] == [{"at": 0, "text": "Baggy 49 DT", "on_word": "49"}]
    assert s2["subtitles"] is False and s2["secs"] == 5
    assert "speech" not in s3["layers"] and "voice" not in s3["made"]       # a scene without words
    # what was made, with its error on the part it is about
    assert s1["made"]["voice"] == {"file": "audio/line0_voice.mp3", "secs": 4.94, "st": "done", "err": "", "rec_secs": 5.1,
                                   "gain": {"of": "audio/line0_voice.mp3", "db": 2.5}}
    assert s1["made"]["picture"]["file"] == "images/scene0_1.jpg" and s1["made"]["picture"]["err"] == ""
    assert s1["made"]["video"] == {"file": "", "st": "error", "err": {"code": "provider_down", "params": {}}}
    assert s2["made"]["video"]["file"] == "clips/scene1_0.mp4"                # files keep their old names
    # no prompts, no notes: the light and the meaning are gone; jobs at fal are found by id
    assert "meaning" not in str(t["scenes"]) and "soft daylight" not in str({k: v for k, v in t.items() if k != "v1"})
    assert t["pending"] == {"s1:video": {"rid": "r1"}, "s2:picture": {"rid": "r2"}, "actor": {"rid": "r3"}}


def test_the_browser_gets_no_fingerprints_and_no_working_data():
    t = T.upgrade(old_ad())
    t["scenes"][0]["made"]["picture"].update(hash="h", usage_id=812)
    seen = T.for_browser(t)
    assert "pending" not in seen and "fal_urls" not in seen and "v1" not in seen
    assert "hash" not in seen["scenes"][0]["made"]["picture"] and "usage_id" not in seen["scenes"][0]["made"]["picture"]


# ---------------------------------------------------------------- the editor's changes
def three() -> dict:
    return T.upgrade(old_ad())


def test_moving_a_scene_keeps_its_layers_and_what_was_made():
    t = three()
    s2 = copy.deepcopy(t["scenes"][1])
    T.move_scene(t, "s2", 0)
    assert [s["id"] for s in t["scenes"]] == ["s2", "s1", "s3"] and t["scenes"][0] == s2
    c = T.classic(t)                                     # today's screens see it moved, with its words
    assert c["script"]["scenes"][0]["image"] == "images/scene1_0.jpg"
    assert c["script"]["lines"][c["script"]["scenes"][0]["line"]]["text"] == "Baggy b 49 DT"


def test_deleting_a_scene_takes_its_layers_and_ids_are_never_reused():
    t = three()
    T.delete_scene(t, "s3")
    assert [s["id"] for s in t["scenes"]] == ["s1", "s2"]
    assert T.add_scene(t) == "s4"                        # not s3 again
    assert t["scenes"][-1]["layers"] == {} and t["scenes"][-1]["made"] == {}   # no layers: the AI decides


def test_a_layer_set_in_every_scene_is_a_copy_in_each():
    t = three()
    T.set_layer(t, ["s1", "s2", "s3"], "sound", {"ambience": "street"})
    t["scenes"][0]["layers"]["sound"]["ambience"] = "cafe"            # changing one scene later is that scene only
    assert [s["layers"]["sound"]["ambience"] for s in t["scenes"]] == ["cafe", "street", "street"]
    T.set_layer(t, ["s2"], "text", [])
    assert "text" not in t["scenes"][1]["layers"]
    T.set_layer(t, ["s1"], "actor", None)
    assert "actor" not in t["scenes"][0]["layers"]
    with pytest.raises(ValueError):
        T.set_layer(t, ["s1"], "props", {})


def test_splitting_a_scene_follows_the_table():
    t = three()
    s1 = t["scenes"][0]
    s1["layers"]["speech"]["text"] = "Asma3 hedhy w 9oli chrayek"
    s1["layers"]["sfx"] = [{"at": 0.5, "sound": "whoosh"}, {"at": 3.5, "sound": "pop"}]
    s1["made"]["video"] = {"file": "clips/s1_0.mp4", "st": "done", "err": "", "secs": 4.94}
    new = T.split_scene(t, "s1", 2.0)
    a, b = t["scenes"][0], t["scenes"][1]
    assert b["id"] == new == "s4" and [s["id"] for s in t["scenes"]] == ["s1", "s4", "s2", "s3"]
    for kind in ("actor", "place", "action", "sound", "music"):          # the picture's layers are copied
        assert b["layers"][kind] == a["layers"][kind]
    assert a["layers"]["speech"]["text"] == "Asma3 hedhy" and b["layers"]["speech"]["text"] == "w 9oli chrayek"
    assert a["layers"]["sfx"] == [{"at": 0.5, "sound": "whoosh"}] and b["layers"]["sfx"] == [{"at": 1.5, "sound": "pop"}]
    assert b["made"]["picture"]["file"] == a["made"]["picture"]["file"]  # both halves keep the picture
    assert a["made"]["voice"]["secs"] == 2.0 and b["made"]["voice"]["from"] == 2.0
    assert round(b["made"]["voice"]["secs"], 2) == 2.94 and b["made"]["video"]["from"] == 2.0   # cut, nothing remade
    with pytest.raises(ValueError):
        T.split_scene(t, "s2", 99)


# ---------------------------------------------------------------- stored as a timeline
def test_an_old_ad_in_the_database_is_upgraded_when_read_and_saved_in_the_new_shape(client, user):
    pid = new_ad(client)["id"]
    old = old_ad() | {"id": pid, "owner_id": user["id"]}
    with repo.edit(pid) as st:                   # as an older version of the app saved it
        st.clear()
        st.update(old)
    seen = client.get(f"/api/projects/{pid}").json()
    assert [s["id"] for s in seen["script"]["scenes"]] == ["s1", "s2", "s3"]
    assert "v1" not in seen and "layers" not in str(seen)           # today's screens: today's shape, with ids
    assert repo.get(pid).get("shape") is None                        # reading changes nothing
    client.put(f"/api/projects/{pid}", json={"name": "Renamed"})
    stored = repo.get(pid)
    assert stored["shape"] == 2 and stored["name"] == "Renamed" and stored["v1"]["script"] == old["script"]


def test_a_saved_script_keeps_each_scenes_id_and_what_was_made_when_scenes_move(client, user):
    pid = new_ad(client)["id"]
    lines = [{"text": "one"}, {"text": "two"}]
    scenes = [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}]
    p = client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": lines, "scenes": scenes}).json()
    ids = [s["id"] for s in p["script"]["scenes"]]
    with projects.edit(pid) as q:
        q["script"]["scenes"][1]["image"] = "images/s2_0.jpg"
    with projects.edit_timeline(pid) as t:                            # something only the timeline holds
        T.set_layer(t, [ids[1]], "sfx", [{"at": 0.2, "sound": "whoosh"}])
    swapped = [{**scenes[1], "id": ids[1], "line": 0}, {**scenes[0], "id": ids[0], "line": 1}]
    p = client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [lines[1], lines[0]], "scenes": swapped}).json()
    assert [s["id"] for s in p["script"]["scenes"]] == [ids[1], ids[0]]
    assert p["script"]["scenes"][0]["image"] == "images/s2_0.jpg"
    assert projects.load_timeline(pid)["scenes"][0]["layers"]["sfx"] == [{"at": 0.2, "sound": "whoosh"}]


def test_a_job_finds_its_scene_by_id_after_it_moved(client, user):
    pid = new_ad(client)["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "a"}, {"text": "b"}],
                                                     "scenes": [{"type": "broll", "line": 0}, {"type": "broll", "line": 1}]})
    with projects.edit_timeline(pid) as t:
        T.move_scene(t, "s1", 1)                       # s1 is now second
    with projects.edit(pid) as p:
        projects.scene_of(p, "s1")["image"] = "images/s1_0.jpg"
    p = projects.load(pid)
    assert [s["id"] for s in p["script"]["scenes"]] == ["s2", "s1"] and p["script"]["scenes"][1]["image"] == "images/s1_0.jpg"
    assert projects.at(p, "s1") == 1 and projects.line_of(p, "s1")["text"] == "a"
