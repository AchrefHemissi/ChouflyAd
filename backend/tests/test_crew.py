"""The production crew (#90): the director plans the whole ad once, the cameraman writes each shot's prompts, the checker
sends them back once. Each role keeps to its job, nothing is paid twice, and a role that fails never blocks an ad."""
import json

import pytest

from app.infrastructure import config
from app.repositories import usage
from app.services import background, crew, llm, projects, prompts, timeline as T
from tests.test_projects import new_ad
from tests.test_timeline import old_ad


def a_shot(n: int, **more) -> dict:
    five = {"eyes": "on the camera", "right_hand": "at the side", "left_hand": "at the side", "body": "standing", "face": "smiling"}
    beat = {"on": "look", "eyes": "on the camera", "hands": "the right hand points", "body": "leans in", "face": "grins"}
    return {"scene": n, "purpose": "stop the thumb", "feeling": "excited", "meaning": f"Line {n}", "start": five,
            "beats": [beat], "shows": "the piping", "framing": "knees", "camera": "static", "light": "soft daylight",
            "person": True, "link": "then the product", "move": "none", "detail": {"what": "", "begins": "", "ends": ""}, **more}


class Crew:
    """The AIs, played by the test: what each role was asked, and what it answers."""

    def __init__(self):
        self.asked: dict[str, list] = {"product": [], "director": [], "cameraman": [], "checker": [], "place": [], "detail": []}
        self.spot = {"seen": True, "begin_x": 0.2, "begin_y": 0.5, "end_x": 0.36, "end_y": 0.87}
        self.shots, self.found, self.written = {}, [], []
        self.look = {"what": "black baggy trousers", "worn_on": "legs", "details": "grey piping", "sides": "front only",
                     "strengths": [{"what": "the grey line", "begins": "the thigh", "ends": "the hem"}]}
        self.down: set[str] = set()
        self.character = "planted, square shoulders, a small sure smile"

    def who(self, system: str) -> str:
        return {crew.PRODUCT_LOOK_ASK: "product", crew.DIRECTOR_ASK: "director", crew.CAMERAMAN_ASK: "cameraman",
                crew.CHECKER_ASK: "checker", prompts.PLACE_LOOK_ASK: "place", crew.FIND_ASK: "detail"}[system]

    async def __call__(self, system, text, images=None, max_tokens=4000, model=None, schema=None, reasoning=None, **kw):
        role = self.who(system)
        self.asked[role].append({"images": images, "model": model, "schema": schema, "room": max_tokens, "text": text}
                                if role in ("product", "place", "detail") else json.loads(text))
        if role in self.down:
            raise RuntimeError("no network")
        if role == "place":
            return "A Tunisian courtyard with white arches, blue doors and olive trees.", {}, "r"
        if role == "detail":
            return json.dumps(self.spot), {}, "r"
        if role == "product":
            return json.dumps(self.look), {}, "r"
        if role == "director":
            scenes = json.loads(text)["scenes"]
            return json.dumps({"line": "From curious to convinced", "character": self.character,
                               "shots": [self.shots.get(s["scene"], a_shot(s["scene"])) for s in scenes]}), {}, "r"
        if role == "cameraman":
            n = len(self.asked["cameraman"])
            return self.written.pop(0) if self.written else json.dumps({"picture": f"Picture {n}", "video": f"Video {n}"}), {}, "r"
        return json.dumps({"problems": self.found.pop(0) if self.found else []}), {}, "r"


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    prompts._cache.clear()
    team = Crew()
    monkeypatch.setattr(llm, "achat", team)
    return team


def the_ad(client) -> tuple[str, list[dict]]:
    """An ad of 3 scenes with its product's photo and its places: its id, and what its scenes say."""
    real, config.MOCK_MODE = config.MOCK_MODE, True              # its first photo isn't looked at: the test counts the calls
    try:
        pid = new_ad(client)["id"]
    finally:
        config.MOCK_MODE = real
    for f in ("uploads/a.jpeg", "uploads/b.jpeg", "images/place_13.jpg", "images/place_18.jpg"):
        (projects.pdir(pid) / f).parent.mkdir(exist_ok=True)
        (projects.pdir(pid) / f).write_bytes(f.encode())
    t = T.upgrade(old_ad())
    for x in t["cast"]["places"]:
        x["from_place"] = None                                  # places of this ad only: no library here
    return pid, prompts.gather_all(t)


def direct(pid, scenes, sid="s1") -> dict:
    return background.run(crew.direct(pid, sid, [dict(s) for s in scenes]))


def test_the_crew_makes_one_shot_list_for_the_whole_ad_and_pays_each_thing_once(client, user, ai):
    pid, scenes = the_ad(client)
    en = direct(pid, scenes)
    assert en["picture"] == "Picture 1" and en["video"] == "Video 1" and en["framing"] == "medium"   # chosen by the seller
    assert en["place_seen"].startswith("A Tunisian") and prompts.ground(en) == "built"      # its place is built in words
    seen = ai.asked["director"][0]
    assert [s["scene"] for s in seen["scenes"]] == [1, 2, 3] and seen["ad"]["ad_kind"] == "auto"      # the whole ad, at once
    assert seen["scenes"][0]["said"] == "Asma3 hedhy" and seen["scenes"][0]["place_seen"].startswith("A Tunisian")
    assert all(s["product_seen"]["worn_on"] == "legs" for s in seen["scenes"])           # the director has seen the product
    assert [f.name for f in ai.asked["product"][0]["images"]] == ["a.jpeg", "b.jpeg"]
    direct(pid, scenes, "s2"); direct(pid, scenes, "s3"); direct(pid, scenes)
    assert len(ai.asked["director"]) == 1 and len(ai.asked["product"]) == 1 and len(ai.asked["place"]) == 2
    assert len(ai.asked["cameraman"]) == 3 and len(ai.asked["checker"]) == 3             # once a shot
    prompts._cache.clear()                                                               # a restart: kept with the ad
    assert direct(pid, scenes)["picture"] == "Picture 1" and len(ai.asked["director"]) == 1
    assert {"director", "cameraman", "checker", "product"} <= {r["step"] for r in usage.for_ad(pid)}


def test_a_changed_scene_is_directed_again_alone_the_others_are_locked(client, user, ai):
    pid, scenes = the_ad(client)
    before = direct(pid, scenes, "s3")
    ai.shots = {n: a_shot(n, feeling="calm") for n in (1, 2, 3)}
    changed = [{**s, "action": "he laughs"} if s["id"] == "s1" else s for s in scenes]
    direct(pid, changed)
    asked = ai.asked["director"][1]["scenes"]
    assert "locked" not in asked[0] and asked[1]["locked"]["feeling"] == asked[2]["locked"]["feeling"] == "excited"
    assert ai.asked["cameraman"][-1]["shot"]["feeling"] == "calm"                         # the new shot…
    assert direct(pid, changed, "s3") == before                                           # …and the third is as it was


def test_the_director_casts_one_character_for_the_product_and_every_shot_plays_it(client, user, ai):
    """Seen on a bodybuilding brand: told to be "warm, like telling a secret", the actor stood on one hip with an open
    palm. Who he plays comes from the product, who buys it and the brand, and stays the same in the whole ad."""
    pid, scenes = the_ad(client)
    scenes = [{**s, "brand": "Hares: for men who train"} for s in scenes]
    direct(pid, scenes); direct(pid, scenes, "s2")
    assert ai.asked["director"][0]["ad"]["brand"] == "Hares: for men who train"
    assert [c["shot"]["character"] for c in ai.asked["cameraman"]] == [ai.character] * 2
    ai.character = "someone else"
    direct(pid, [{**s, "action": "he nods"} if s["id"] == "s1" else s for s in scenes])              # one scene changes
    assert ai.asked["director"][1]["ad"]["character"] == ai.asked["cameraman"][-1]["shot"]["character"] != "someone else"


def test_the_brand_tells_the_director_what_it_is(client, user, monkeypatch):
    from app.repositories import brands
    pid = new_ad(client)["id"]
    me = client.get("/api/auth/me").json()["id"]
    b = brands.insert(me, "Hares", "Gym wear for men who train")
    t = T.upgrade(old_ad())
    t["ad"]["brand_id"] = b["id"]
    monkeypatch.setattr(projects, "load_timeline", lambda p: t)
    assert {s["brand"] for s in background.run(crew.scenes_of(pid))} == {"Hares: Gym wear for men who train"}
    t["ad"]["brand_id"] = 0
    assert {s["brand"] for s in background.run(crew.scenes_of(pid))} == {"Hares"}


def test_scenes_made_at_the_same_time_wait_for_the_same_shot_list(client, user, ai):
    import asyncio
    pid, scenes = the_ad(client)

    async def all_at_once():
        return await asyncio.gather(*(crew.direct(pid, s, [dict(x) for x in scenes]) for s in ("s1", "s2", "s3")))
    made = background.run(all_at_once())
    assert len(ai.asked["director"]) == 1 and all(x["picture"] for x in made)


def test_the_checker_sends_a_wrong_prompt_back_once(client, user, ai):
    pid, scenes = the_ad(client)
    ai.found = [[{"where": "picture", "what": "The hand already points: it happens in the beats."}], [{"where": "video", "what": "x"}]]
    assert direct(pid, scenes)["picture"] == "Picture 2"
    again = ai.asked["cameraman"][1]
    assert again["fix"] == ["picture: The hand already points: it happens in the beats."] and again["before"]["picture"] == "Picture 1"
    assert len(ai.asked["checker"]) == 1 and ai.asked["checker"][0]["asked"]["said"] == "Asma3 hedhy"     # once, no loop


@pytest.mark.parametrize("video,bad", [
    ("On \"look\": he lowers his eyes to the trousers", True), ("he glances down at his leg", True),
    ("he looks at the trousers", True), ("his eyes stay on the camera, he looks at the camera", False),
    ("he points down and never looks away", False), ("without looking down he points at the piping", False)])
def test_code_catches_someone_talking_who_looks_away_even_if_the_checker_does_not(video, bad):
    """The lips are synced: a face that looks down is a lost take."""
    assert bool(crew._problems("talking", {"picture": "", "video": video}, [])) is bad
    assert crew._problems("broll", {"picture": "", "video": video}, []) == []


def test_a_remark_about_the_language_is_not_a_problem():
    """Seen with the real AI: it asked for the Derja words back, but the voice is recorded and the models read English."""
    said = {"where": "video", "what": "The line is in English while the seller speaks Tunisian Arabic."}
    hand = {"where": "video", "what": "The left hand points, the shot says the right one."}
    assert crew._problems("talking", {"picture": "", "video": ""}, [said, hand]) == ["video: " + hand["what"]]


def test_the_crew_starts_while_the_seller_reads_and_is_not_paid_twice(client, user, ai, monkeypatch):
    """The button "Make the pictures" appears: the shot list is already being made."""
    import asyncio
    pid, scenes = the_ad(client)
    monkeypatch.setattr(prompts, "gather_all", lambda *a: [dict(s) for s in scenes])
    monkeypatch.setattr(projects, "load", lambda p: {"script": old_ad()["script"]})

    async def both():
        await asyncio.gather(crew.prepare(pid), crew.direct(pid, "s1", [dict(s) for s in scenes]))
    background.run(both())
    assert [len(ai.asked[r]) for r in ("product", "place", "director", "cameraman", "checker")] == [1, 2, 1, 1, 1]
    monkeypatch.setattr(projects, "load", lambda p: 1 / 0)
    background.run(crew.prepare(pid))                                                          # never an error


def test_the_shot_keeps_what_the_seller_chose_and_what_our_models_can_film(client, user, ai):
    pid, scenes = the_ad(client)
    for s in scenes:
        s["framing"] = s["camera"] = ""
    ai.shots = {1: a_shot(1, framing="full"), 2: a_shot(2, framing="seated", camera="slow orbit", person=False), 3: a_shot(3, framing="knees")}
    one, two, three = (direct(pid, scenes, s) for s in ("s1", "s2", "s3"))
    assert (one["framing"], two["framing"], three["framing"]) == ("knees", "full", "full")     # talking: never full body
    assert two["camera"] == "slow push-in" and (one["person"], two["person"]) == ("yes", "no") and one["worn"] == "yes"
    chosen = [{**s, "framing": "close", "camera": "slow pan"} for s in scenes]
    got = direct(pid, chosen)
    assert (got["framing"], got["camera"]) == ("close", "slow pan")                            # by hand: it wins
    ai.look = {**ai.look, "worn_on": "not worn"}
    prompts._cache.clear(); prompts._saved_file(pid).unlink()
    assert direct(pid, scenes)["worn"] == "no"                                                 # a perfume is never worn


def test_a_role_that_fails_never_blocks_the_ad_and_is_asked_again(client, user, ai, monkeypatch):
    pid, scenes = the_ad(client)
    ai.down = {"director"}
    en = direct(pid, scenes)
    assert "picture" not in en and en["pose"] == "hands on hips"                                # as typed
    ai.down = {"checker", "product"}
    assert direct(pid, scenes)["picture"] == "Picture 1"                                        # unread, but made
    ai.down = set()
    ai.written = ['{"picture": "Half an answ', json.dumps({"picture": "Whole", "video": "Whole"})]
    ai.shots = {1: a_shot(1, feeling="joyful")}
    changed = [{**s, "note": "smile more"} for s in scenes]
    assert "picture" not in direct(pid, changed)                                                # cut: not kept…
    assert direct(pid, changed)["picture"] == "Whole"                                           # …asked again
    ai.shots = {1: {"scene": 1, "beats": []}}
    assert "picture" not in direct(pid, [{**s, "note": "again"} for s in scenes])               # a shot with nothing in it
    monkeypatch.setattr(config, "MOCK_MODE", True)
    n = sum(len(v) for v in ai.asked.values())
    assert "picture" not in direct(pid, scenes) and sum(len(v) for v in ai.asked.values()) == n  # test mode: no AI


def test_new_instructions_direct_the_ad_again(client, user, ai, monkeypatch):
    pid, scenes = the_ad(client)
    direct(pid, scenes)
    monkeypatch.setattr(crew, "CAMERAMAN_ASK", crew.CAMERAMAN_ASK + " New rule.")
    direct(pid, scenes)
    assert len(ai.asked["cameraman"]) == 2 and len(ai.asked["director"]) == 1                   # only the role that changed


def test_scenes_that_share_a_picture_start_the_same_and_a_product_shot_follows():
    old = old_ad()
    old["script"]["scenes"] = [{**old["script"]["scenes"][0], "image_prompt": ""}, {**old["script"]["scenes"][1], "cast": None, "place": 1},
                               {**old["script"]["scenes"][0], "image_prompt": "", "id": None}]
    one, two, three = prompts.gather_all(T.upgrade(old))
    assert one["starts_from"] is None and three["starts_from"] == 1 and two["follows"] and not one["follows"]
    assert one["product_images"] == ["uploads/a.jpeg", "uploads/b.jpeg"]


def test_each_role_is_told_its_own_job_only():
    assert "your\nshot list" in crew.DIRECTOR_ASK and "eyes stay on the camera the whole time" in crew.DIRECTOR_ASK
    assert "You add no idea" in crew.CAMERAMAN_ASK and "nothing new" in crew.CHECKER_ASK
    assert "Never the generic influencer body" in crew.DIRECTOR_ASK and "feet stay planted" in crew.DIRECTOR_ASK
    assert "ONE for a line under 5 seconds" in crew.DIRECTOR_ASK and "the chin staying up" in crew.DIRECTOR_ASK
    for rule in ("never pull", "Nobody turns around", "ONE thing moves", "BIG enough", '"seated" on a low step'):
        assert rule in crew.DIRECTOR_ASK and rule not in crew.CAMERAMAN_ASK                     # decided in one place
