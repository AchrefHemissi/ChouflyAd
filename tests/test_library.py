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
