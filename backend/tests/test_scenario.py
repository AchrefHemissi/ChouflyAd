"""The AI scenario: the person's text planned into talking blocks and product shots."""
import pytest

from app.infrastructure import config
from app.services import assemble, jobs, media, prompts, scenario
from app.services.errors import AppError
from tests.test_projects import new_ad
from tests.waiting import wait_until

HARES = ("Asma3 hedhy w 9oli chrayek: Hares jebetlek el look el kemel, baggy w compression. "
         "Baggy wa7dou b 49 DT, to7fa fanneya bikamel ma3na el kalima. "
         "Touche el ebde3 mta3 Hares dhahra fil 9mech eli yab9a wa9ef 3al bdan, w fih coupe special.")


def _blocks():
    ws = scenario.words(HARES)
    b = ws.index("Baggy")
    t = ws.index("Touche")
    return ws, [
        {"first": 0, "last": b - 1, "type": "talking", "scenario": "points at the camera, then opens his arms"},
        {"first": b, "last": t - 1, "type": "broll", "scenario": "close-up of the baggy pants, slow pan"},
        {"first": t, "last": len(ws) - 1, "type": "talking", "scenario": "turns slightly to show the cut"},
    ]


def test_blocks_keep_the_persons_own_words_in_order():
    ws, blocks = _blocks()
    sc = scenario.to_script(ws, blocks)
    assert " ".join(l["text"] for l in sc["lines"]).split() == ws
    assert [s["type"] for s in sc["scenes"]] == ["talking", "broll", "talking"]
    assert [s["line"] for s in sc["scenes"]] == [0, 1, 2]
    assert sc["scenes"][1]["motion_prompt"] == "close-up of the baggy pants, slow pan"     # the scenario
    assert all(not s["overlay"] and not s["image_prompt"] and not s["emotion"] for s in sc["scenes"])   # nothing hidden


def test_gaps_and_overlaps_are_closed():
    ws, blocks = _blocks()
    blocks[0]["last"] = 3                     # a gap after the first block
    blocks[2]["first"] = blocks[1]["first"] + 2   # an overlap with the second
    sc = scenario.to_script(ws, blocks)
    assert " ".join(l["text"] for l in sc["lines"]).split()[:5] == ws[:5]
    assert len(" ".join(l["text"] for l in sc["lines"]).split()) == len(ws)


def test_talking_blocks_in_a_row_become_one_clip():
    ws, blocks = _blocks()
    blocks[1]["type"] = "talking"            # three talking blocks: 1+2 fit in 12 s, 3 doesn't fit with them
    sc = scenario.to_script(ws, blocks)
    assert [s["type"] for s in sc["scenes"]] == ["talking", "talking"]
    first = sc["scenes"][0]
    assert sc["lines"][0]["text"].startswith("Asma3") and "kalima" in sc["lines"][0]["text"]
    assert first["motion_prompt"] == "points at the camera, then opens his arms, then close-up of the baggy pants, slow pan"


def test_talking_blocks_too_long_together_stay_apart():
    ws = ("w " * 25 + "a.").split() + ("b " * 25 + "c.").split()
    k = 26
    sc = scenario.to_script(ws, [{"first": 0, "last": k - 1, "type": "talking"},
                                 {"first": k, "last": len(ws) - 1, "type": "talking"}])
    assert len(sc["scenes"]) == 2


def test_a_block_too_long_for_one_clip_is_cut():
    ws = ("w " * 60 + "fin.").split()
    sc = scenario.to_script(ws, [{"first": 0, "last": len(ws) - 1, "type": "talking", "action": "smiles"}])
    assert len(sc["lines"]) > 1
    assert all(scenario.script_writer.seconds(l["text"]) <= scenario.TALKING_MAX for l in sc["lines"])
    assert all(s["motion_prompt"] == "smiles" for s in sc["scenes"])


def test_hook_and_call_to_action_are_said_to_the_camera():
    ws, blocks = _blocks()
    blocks[0]["type"] = blocks[2]["type"] = "broll"
    sc = scenario.to_script(ws, blocks)
    assert sc["scenes"][0]["type"] == "talking" and sc["scenes"][-1]["type"] == "talking"


def test_the_prompts_say_in_english_what_is_said_and_how():
    talk = {"type": "talking", "meaning": "Listen to this", "emotion": "excited", "motion_prompt": "opens his arms"}
    act = prompts.acting(talk, "first")
    assert 'says to the camera: "Listen to this"' in act and "Tone: excited" in act and "opens his arms" in act
    shot = {"type": "broll", "image_prompt": "close-up of the baggy pants", "shot": "close", "motion_prompt": "slow pan"}
    assert "close-up shot" in prompts.scene_image(shot, has_actor=True)
    assert "nobody talks" in prompts.scene_motion(shot)
    assert "says to the camera" not in prompts.acting({"type": "talking"}, "first")   # no scenario: as before


def test_the_label_appears_on_its_word():
    text = "Baggy wa7dou b 49 DT, to7fa fanneya"
    t = assemble.cue_time(text, "49", 4.0)
    assert 0.5 < t < 2.0
    assert assemble.cue_time(text, "", 4.0) == 0 and assemble.cue_time(text, "99", 4.0) == 0


def test_framed_pictures_get_no_extra_punch_in():
    sc = [{"type": "talking", "shot": "medium"}, {"type": "talking", "shot": "full"}, {"type": "broll"}]
    assert assemble.framings(sc) == [None, None, None]


def test_recordings_are_brought_to_the_same_loudness():
    assert media.gain_to(-26.0) == 10.0 and media.gain_to(-10.0) == -6.0
    assert media.gain_to(None) == 0.0 and media.gain_to(-45.0) == 20.0


def test_plan_route_returns_a_scenario_that_saves_and_costs_its_credits(client, user):
    ad = new_ad(client)
    before = client.get("/api/account/credits").json()["balance"]
    r = client.post(f"/api/projects/{ad['id']}/script/plan", json={"text": HARES})
    assert r.status_code == 200, r.text
    sc = r.json()
    assert sc["lines"] and sc["scenes"][0]["type"] == "talking" and sc["scenes"][0]["motion_prompt"]
    assert client.get("/api/account/credits").json()["balance"] == before - 2
    body = {k: sc[k] for k in ("actor_prompt", "lines", "scenes")}
    saved = client.put(f"/api/projects/{ad['id']}/script", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["script"]["scenes"][0]["shot"] == sc["scenes"][0]["shot"]


def test_a_second_plan_while_one_runs_is_refused(client, user):
    ad = new_ad(client)
    with jobs._lock:
        jobs._running.add((ad["id"], "plan"))
    try:
        with pytest.raises(AppError) as e:
            jobs.plan(ad["id"], HARES)
        assert e.value.code == "already_running"
    finally:
        jobs._running.discard((ad["id"], "plan"))


def test_mock_mode_is_on_for_tests():
    assert config.MOCK_MODE


def credits_waits(v, j):
    from app.services import credits as cr
    return cr.waits_for_clip(v["script"]["scenes"], j)


def _wait(client, pid, done):
    def check():
        v = client.get(f"/api/projects/{pid}").json()
        return v if done(v) else None
    return wait_until(check, "the job finishing")


def test_a_planned_ad_recorded_block_by_block_builds(client, user, tmp_path):
    """The whole new flow in test mode: plan, record each block on its own, generate, put together."""
    import subprocess
    pid = new_ad(client)["id"]
    client.post("/api/account/consent", json={"kind": "voice"})
    sc = client.post(f"/api/projects/{pid}/script/plan", json={"text": HARES}).json()
    client.put(f"/api/projects/{pid}/script", json={k: sc[k] for k in ("actor_prompt", "lines", "scenes")})
    for i, vol in enumerate([0.1, 0.8, 0.3][:len(sc["lines"])] + [0.5] * max(0, len(sc["lines"]) - 3)):
        wav = tmp_path / f"b{i}.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=f=220:d=2.5", "-af", f"volume={vol}",
                        str(wav)], capture_output=True, check=True)
        with open(wav, "rb") as f:
            assert client.post(f"/api/projects/{pid}/lines/{i}/recording", files={"audio": ("b.wav", f, "audio/wav")}).status_code == 200
        assert client.post(f"/api/projects/{pid}/lines/{i}/convert").status_code == 202
        _wait(client, pid, lambda v: v["script"]["lines"][i]["st"] == "done")
    client.post(f"/api/projects/{pid}/actor")
    _wait(client, pid, lambda v: v["actor"]["image"])
    client.post(f"/api/projects/{pid}/images/all")
    _wait(client, pid, lambda v: all(s["image"] or credits_waits(v, j) for j, s in enumerate(v["script"]["scenes"])))
    client.post(f"/api/projects/{pid}/clips/all")
    _wait(client, pid, lambda v: all(s["clip"] for s in v["script"]["scenes"]))
    assert client.post(f"/api/projects/{pid}/final").status_code == 202
    v = _wait(client, pid, lambda v: v["final"].get("st") in ("done", "error"))
    assert v["final"]["st"] == "done", v["final"]


def test_one_sheet_goes_into_every_prompt():
    ws, blocks = _blocks()
    sc = scenario.to_script(ws, blocks)
    sc["sheet"] = {"wardrobe": "black compression tee, baggy pants", "place": "La Marsa street", "light": "warm sun"}
    sheet = prompts.sheet_text(sc)
    assert sheet.startswith("Character: ") and "Wearing: black compression tee" in sheet and "Place: La Marsa street" in sheet
    s0, s1 = sc["scenes"][0], sc["scenes"][1]
    for text in (prompts.scene_image(s0, True, sheet=sheet), prompts.acting(s0, "first", sheet),
                 prompts.scene_motion(s1, sheet)):
        assert text.startswith(sheet)


def test_the_sheet_is_saved_with_the_script(client, user):
    pid = new_ad(client)["id"]
    sc = client.post(f"/api/projects/{pid}/script/plan", json={"text": HARES}).json()
    body = {k: sc[k] for k in ("actor_prompt", "lines", "scenes")}
    body["sheet"] = {"wardrobe": "black tee", "place": "Tunis medina", "light": "soft"}
    saved = client.put(f"/api/projects/{pid}/script", json=body).json()
    assert saved["script"]["sheet"]["place"] == "Tunis medina"


def test_a_camera_move_and_a_spot_go_into_the_prompts():
    s = [{"type": "talking", "camera": "handheld"}, {"type": "broll", "camera": "slow orbit", "setting": "by the shop window"},
         {"type": "talking"}]
    assert prompts.scene_motion(s[1]).startswith("Camera: slow orbit.")
    assert "by the shop window" in prompts.scene_image(s[1], True)
    assert "camera: handheld" in prompts.acting(s[0], "first") and "stable camera" not in prompts.acting(s[0], "first")
    assert "stable camera" in prompts.acting(s[2], "last")


def test_the_ad_format_guides_the_plan(client, user, monkeypatch):
    pid = new_ad(client)["id"]
    assert client.put(f"/api/projects/{pid}", json={"format": "try_on"}).json()["format"] == "try_on"
    assert client.put(f"/api/projects/{pid}", json={"format": "nope"}).status_code == 422
    seen = {}
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(scenario.llm, "chat", lambda system, text, *a, **k: (
        seen.update(text=text) or '{"blocks": [{"first": 0, "last": 99, "type": "talking"}]}', {}, "g"))
    monkeypatch.setattr(scenario.costs, "llm_call", lambda *a, **k: None)
    jobs.plan(pid, HARES)
    assert seen["text"].startswith("Ad format to follow: TRY-ON")


def test_each_scene_gets_pictures_to_choose_from(client, user, monkeypatch):
    monkeypatch.setattr(config, "SCENE_IMAGE_OPTIONS", 3)            # one by default; up to 4 if wanted
    pid = new_ad(client)["id"]
    sc = client.post(f"/api/projects/{pid}/script/plan", json={"text": HARES}).json()
    client.put(f"/api/projects/{pid}/script", json={k: sc[k] for k in ("actor_prompt", "lines", "scenes")})
    client.post(f"/api/projects/{pid}/actor")
    _wait(client, pid, lambda v: v["actor"]["image"])
    assert client.post(f"/api/projects/{pid}/scenes/0/image").status_code == 202
    v = _wait(client, pid, lambda v: v["script"]["scenes"][0]["st_image"] == "done")
    opts = v["script"]["scenes"][0]["options"]
    assert len(opts) == config.SCENE_IMAGE_OPTIONS and v["script"]["scenes"][0]["image"] == opts[0]
    r = client.post(f"/api/projects/{pid}/scenes/0/pick/2")
    assert r.status_code == 200 and r.json()["script"]["scenes"][0]["image"] == opts[2]
    assert client.post(f"/api/projects/{pid}/scenes/0/pick/9").status_code == 404


def test_the_sound_of_the_place_is_made_once_and_mixed_under_the_voice(client, user, tmp_path):
    from app.services import generators
    pid = new_ad(client)["id"]
    from app.services import background
    a = background.run(generators.ambience(pid, "shop"))
    assert a and a.is_file() and background.run(generators.ambience(pid, "shop")) == a          # kept for the next ad
    assert background.run(generators.ambience(pid, "none")) is None and background.run(generators.ambience(pid, "moon")) is None
    segs = [tmp_path / "s.mov"]
    cmd = assemble.join_command(segs, [2.0], tmp_path / "o.mp4", None, None, None, a)
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "amix=inputs=2" in graph and str(a) in cmd


def test_a_product_shot_after_a_talking_scene_starts_from_the_end_of_its_video(client, user, tmp_path):
    """Images first (the product shot waits), then the videos: the talking clip is made, the product shot's
    picture is made from its last frame, then its video."""
    import subprocess
    from app.services import credits as cr
    pid = new_ad(client)["id"]
    client.post("/api/account/consent", json={"kind": "voice"})
    ws, blocks = _blocks()
    sc = scenario.to_script(ws, blocks)
    client.put(f"/api/projects/{pid}/script", json={k: sc[k] for k in ("actor_prompt", "lines", "scenes")})
    for i in range(3):
        wav = tmp_path / f"b{i}.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=f=220:d=4.5", str(wav)], capture_output=True, check=True)
        with open(wav, "rb") as f:
            client.post(f"/api/projects/{pid}/lines/{i}/recording", files={"audio": ("b.wav", f, "audio/wav")})
        client.post(f"/api/projects/{pid}/lines/{i}/convert")
        _wait(client, pid, lambda v: v["script"]["lines"][i]["st"] == "done")
    client.post(f"/api/projects/{pid}/actor")
    _wait(client, pid, lambda v: v["actor"]["image"])
    client.post(f"/api/projects/{pid}/images/all")
    v = _wait(client, pid, lambda v: v["script"]["scenes"][0]["image"] and v["script"]["scenes"][2]["image"])
    assert not v["script"]["scenes"][1]["image"] and cr.waits_for_clip(v["script"]["scenes"], 1)
    client.post(f"/api/projects/{pid}/clips/all")
    v = _wait(client, pid, lambda v: all(s["clip"] for s in v["script"]["scenes"]))
    from app.services import projects as pj
    assert list((pj.pdir(pid) / "images").glob("s2_from_s1_*.jpg"))        # the last frame it started from (files named by scene id)


def test_one_picture_per_scene_by_default(client, user):
    pid = new_ad(client)["id"]
    sc = client.post(f"/api/projects/{pid}/script/plan", json={"text": HARES}).json()
    client.put(f"/api/projects/{pid}/script", json={k: sc[k] for k in ("actor_prompt", "lines", "scenes")})
    client.post(f"/api/projects/{pid}/actor")
    _wait(client, pid, lambda v: v["actor"]["image"])
    client.post(f"/api/projects/{pid}/scenes/0/image")
    v = _wait(client, pid, lambda v: v["script"]["scenes"][0]["st_image"] == "done")
    assert v["script"]["scenes"][0]["image"] and v["script"]["scenes"][0]["options"] == []


def test_the_place_is_picked_once_and_every_scene_is_made_in_it(client, user):
    from app.services import generators
    pid = new_ad(client)["id"]
    sc = client.post(f"/api/projects/{pid}/script/plan", json={"text": HARES}).json()
    client.put(f"/api/projects/{pid}/script", json={k: sc[k] for k in ("actor_prompt", "lines", "scenes")})
    before = client.get("/api/account/credits").json()["balance"]
    assert client.post(f"/api/projects/{pid}/place", json={"description": "a café terrace in Sidi Bou Said"}).status_code == 202
    v = _wait(client, pid, lambda v: v["place"]["st"] == "done")
    assert len(v["place"]["options"]) == config.PLACE_IMAGE_OPTIONS and v["place"]["description"].startswith("a café")
    from app.services import credits as cr
    assert client.get("/api/account/credits").json()["balance"] == before - cr.PRICE["image"] * config.PLACE_IMAGE_OPTIONS
    r = client.post(f"/api/projects/{pid}/place/pick/1")
    assert r.json()["place"]["image"] == v["place"]["options"][1]
    assert "café terrace in Sidi Bou Said" in prompts.place_image({}, "a café terrace in Sidi Bou Said")
    assert "the place shown in the last reference image" in prompts.scene_image({"type": "talking"}, True, True, in_place=True)


def test_planning_waits_for_a_product_photo(client, user):
    """#50: the scenes come after the product; planning them (paid) is refused while the ad has no photo."""
    ad = client.post("/api/projects", json={}).json()
    assert ad["photos"] == []
    r = client.post(f"/api/projects/{ad['id']}/script/plan", json={"text": HARES})
    assert r.status_code == 400 and r.json()["detail"] == "product_first"
