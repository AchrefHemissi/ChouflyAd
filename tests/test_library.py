"""The libraries outside any ad: actors and places made once, reused in every ad."""
import time

from app.infrastructure import config
from tests.test_projects import new_ad


def _wait(client, done, tries=200):
    for _ in range(tries):
        v = client.get("/api/library").json()
        if done(v):
            return v
        time.sleep(0.05)
    raise AssertionError("not done")


def test_an_actor_made_from_the_library_page_is_kept_and_the_workspace_stays_hidden(client, user):
    assert client.post("/api/library/actor", json={"description": ""}).status_code == 400
    assert client.post("/api/library/actor", json={"description": "Photorealistic man, 30, curly hair"}).status_code == 202
    v = _wait(client, lambda v: v["actor"]["st"] == "done")
    assert len(v["actor"]["options"]) == config.ACTOR_IMAGE_OPTIONS
    client.post("/api/library/actor/pick/1")
    mine = [a for a in client.get("/api/actors").json() if a["mine"]]
    assert any(a["prompt"].startswith("Photorealistic man, 30") for a in mine)
    assert all(not p.get("workspace") for p in client.get("/api/projects").json())     # never listed as an ad
    assert client.get("/api/library").json()["pid"] == v["pid"]                           # always the same one


def test_a_place_made_once_is_used_in_any_ad_for_free(client, user):
    from app.services import credits
    client.post("/api/library/place", json={"description": "a white café terrace in Sidi Bou Said"})
    _wait(client, lambda v: v["place"].get("st") == "done")
    lib = client.get("/api/places").json()
    assert lib and lib[0]["description"].startswith("a white café")
    assert client.get(f"/api/places/{lib[0]['id']}/image").status_code == 200
    ad = new_ad(client)
    before = credits.status(user["id"])["balance"]
    r = client.post(f"/api/projects/{ad['id']}/place/use", json={"place_id": lib[0]["id"]})
    assert r.status_code == 200 and r.json()["place"]["image"] and r.json()["place"]["description"].startswith("a white")
    assert credits.status(user["id"])["balance"] == before
    assert client.delete(f"/api/places/{lib[0]['id']}").status_code == 200
    assert client.get("/api/places").json() == []


def test_someone_elses_place_is_not_theirs(client, user, second_user):
    client.post("/api/library/place", json={"description": "a gym in Tunis"})
    _wait(client, lambda v: v["place"].get("st") == "done")
    pid = client.get("/api/places").json()[0]["id"]
    other = second_user()
    assert other.get(f"/api/places/{pid}/image").status_code == 404
    theirs = other.post("/api/projects", data={"name": "x", "brand": "", "info": ""}).json()
    assert other.post(f"/api/projects/{theirs['id']}/place/use", json={"place_id": pid}).status_code == 404


def test_an_ad_can_have_several_places_one_per_scene(client, user):
    from app.services import credits, prompts
    for d in ("a sunny street in La Marsa", "a small clothing shop in Tunis"):
        client.post("/api/library/place", json={"description": d})
        _wait(client, lambda v: v["place"].get("st") == "done")
    lib = client.get("/api/places").json()
    ad = new_ad(client)
    script = {"actor_prompt": "", "lines": [{"text": f"l{i}"} for i in range(3)],
              "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "talking", "line": 2}]}
    client.put(f"/api/projects/{ad['id']}/script", json=script)
    for x in reversed(lib):
        client.post(f"/api/projects/{ad['id']}/place/use", json={"place_id": x["id"]})
    v = client.post(f"/api/projects/{ad['id']}/place/use", json={"place_id": lib[0]["id"]}).json()   # already there
    assert len(v["places"]) == 2 and v["place"]["image"] == v["places"][0]["image"]
    v = client.put(f"/api/projects/{ad['id']}/scenes/2/place", json={"place": 1}).json()
    sc = v["script"]["scenes"]
    assert sc[2]["place"] == 1 and sc[0]["place"] is None
    assert not credits.shares_anchor(sc, 2)                 # another place: its own picture
    assert not credits.follows_talking(sc, 1) or credits.place_of(sc[1]) == credits.place_of(sc[0])
    assert client.put(f"/api/projects/{ad['id']}/scenes/2/place", json={"place": 5}).status_code == 404
    saved = client.put(f"/api/projects/{ad['id']}/script", json={**script, "scenes": [
        {**s, "place": s["place"]} for s in [{"type": "talking", "line": 0, "place": None},
                                              {"type": "broll", "line": 1, "place": None},
                                              {"type": "talking", "line": 2, "place": 1}]]}).json()
    assert saved["script"]["scenes"][2]["place"] == 1          # kept when the script is saved again
    v = client.delete(f"/api/projects/{ad['id']}/places/0").json()
    assert len(v["places"]) == 1 and v["script"]["scenes"][2]["place"] is None     # its place moved up to first
    assert "Place: a small clothing shop" in prompts.sheet_text({"sheet": {"place": "x"}}, "a small clothing shop")


def test_kept_actors_and_places_get_a_name_and_tags_that_can_be_changed(client, user):
    client.post("/api/library/actor", json={"description": "Photorealistic young Tunisian woman, 27, casual, smiling"})
    _wait(client, lambda v: v["actor"]["st"] == "done")
    for _ in range(100):
        mine = [a for a in client.get("/api/actors").json() if a["mine"]]
        if mine and mine[0]["name"]:
            break
        time.sleep(0.05)
    a = mine[0]
    assert a["gender"] == "woman" and a["name"] and "about 27" in a["tags"]
    out = client.patch(f"/api/actors/{a['id']}", json={"name": "Sarra", "tags": ["Sporty", " about 25 "]}).json()
    me = next(x for x in out if x["id"] == a["id"])
    assert me["name"] == "Sarra" and me["tags"] == ["sporty", "about 25"]

    client.post("/api/library/place", json={"description": "a sunny street in La Marsa"})
    _wait(client, lambda v: v["place"].get("st") == "done")
    for _ in range(100):
        pl = client.get("/api/places").json()
        if pl and pl[0]["name"]:
            break
        time.sleep(0.05)
    assert pl[0]["name"].startswith("Sunny street") and pl[0]["tags"] == ["outdoor"]
    assert client.patch(f"/api/places/{pl[0]['id']}", json={"name": "La Marsa"}).json()[0]["name"] == "La Marsa"


def test_only_the_owner_renames(client, user, second_user):
    client.post("/api/library/place", json={"description": "a gym"})
    _wait(client, lambda v: v["place"].get("st") == "done")
    pid = client.get("/api/places").json()[0]["id"]
    assert second_user().patch(f"/api/places/{pid}", json={"name": "x"}).status_code == 404


def test_each_scene_picks_one_place_and_the_ad_keeps_only_the_places_in_use(client, user):
    for d in ("a sunny street in La Marsa", "a small clothing shop in Tunis", "a café terrace"):
        client.post("/api/library/place", json={"description": d})
        _wait(client, lambda v: v["place"].get("st") == "done")
    street, shop, cafe = sorted(client.get("/api/places").json(), key=lambda x: x["id"])
    ad = new_ad(client)
    script = {"actor_prompt": "", "lines": [{"text": f"l{i}"} for i in range(3)],
              "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "talking", "line": 2}]}
    client.put(f"/api/projects/{ad['id']}/script", json=script)
    url = f"/api/projects/{ad['id']}/scenes/{{}}/place-from-library"
    v = client.put(url.format(0), json={"place_id": street["id"]}).json()
    assert [p["from_place"] for p in v["places"]] == [street["id"]]                 # every scene uses the first
    v = client.put(url.format(2), json={"place_id": shop["id"]}).json()
    assert [p["from_place"] for p in v["places"]] == [street["id"], shop["id"]]
    assert [s["place"] for s in v["script"]["scenes"]] == [None, None, 1]
    v = client.put(url.format(2), json={"place_id": cafe["id"]}).json()               # the shop is no longer used
    assert [p["from_place"] for p in v["places"]] == [street["id"], cafe["id"]]
    assert [s["place"] for s in v["script"]["scenes"]] == [None, None, 1]
    for j in range(3):                                                               # one place for every scene
        v = client.put(url.format(j), json={"place_id": cafe["id"]}).json()
    assert [p["from_place"] for p in v["places"]] == [cafe["id"]]
    assert all(s["place"] is None for s in v["script"]["scenes"])


def test_each_scene_can_have_its_own_actor_and_only_matching_scenes_share_a_picture(client, user):
    from app.services import credits
    for d in ("Photorealistic man, 30, curly hair", "Photorealistic woman, 25, short hair"):
        client.post("/api/library/actor", json={"description": d})
        _wait(client, lambda v: v["actor"]["st"] == "done")
    man, woman = sorted([a for a in client.get("/api/actors").json() if a["mine"]], key=lambda x: x["id"])
    ad = new_ad(client)
    script = {"actor_prompt": "", "lines": [{"text": f"l{i}"} for i in range(3)],
              "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "talking", "line": 2}]}
    client.put(f"/api/projects/{ad['id']}/script", json=script)
    url = f"/api/projects/{ad['id']}/scenes/{{}}/actor-from-library"
    v = client.put(url.format(0), json={"actor_id": man["id"]}).json()          # no actor yet: he is the ad's actor
    assert v["actor"]["from_actor"] == man["id"] and all(not s.get("cast") for s in v["script"]["scenes"])
    v = client.put(url.format(2), json={"actor_id": woman["id"]}).json()
    S = v["script"]["scenes"]
    assert S[2]["cast"]["from_actor"] == woman["id"] and S[2]["cast"]["image"]
    assert not credits.shares_anchor(S, 2)                                      # another actor: her own picture
    client.put(f"/api/projects/{ad['id']}/script", json={**script, "lines": [{"text": "new"}] + script["lines"][1:]})
    S = client.get(f"/api/projects/{ad['id']}").json()["script"]["scenes"]
    assert S[2]["cast"]["from_actor"] == woman["id"]                            # saving the script keeps it
    v = client.put(url.format(2), json={"actor_id": man["id"]}).json()          # back to the ad's actor
    assert not v["script"]["scenes"][2].get("cast") and credits.shares_anchor(v["script"]["scenes"], 2)
    v = client.put(url.format(1), json={"actor_id": woman["id"], "every": True}).json()
    assert v["actor"]["from_actor"] == woman["id"] and all(not s.get("cast") for s in v["script"]["scenes"])


def test_a_scene_picture_keeps_the_actor_and_place_it_was_made_with(client, user):
    from app.services import projects
    client.post("/api/library/actor", json={"description": "Photorealistic man, 30"})
    _wait(client, lambda v: v["actor"]["st"] == "done")
    client.post("/api/library/place", json={"description": "a sunny street"})
    _wait(client, lambda v: v["place"].get("st") == "done")
    man = [a for a in client.get("/api/actors").json() if a["mine"]][0]
    street = client.get("/api/places").json()[0]
    ad = new_ad(client)
    script = {"actor_prompt": "", "lines": [{"text": "l0"}, {"text": "l1"}],
              "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}]}
    client.put(f"/api/projects/{ad['id']}/script", json=script)
    client.put(f"/api/projects/{ad['id']}/scenes/0/actor-from-library", json={"actor_id": man["id"]})
    client.put(f"/api/projects/{ad['id']}/scenes/0/place-from-library", json={"place_id": street["id"]})
    client.post(f"/api/projects/{ad['id']}/images/all")
    for _ in range(100):
        sc = projects.load(ad["id"])["script"]["scenes"]
        if sc[0]["image"]:
            break
        time.sleep(0.05)
    sc = projects.load(ad["id"])["script"]["scenes"]
    assert sc[0]["made_from"] == {"actor": man["id"], "place": street["id"]}     # the timeline compares with these
