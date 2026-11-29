"""The actor library: the default actor is made once, then free for every ad and every account."""
import time

from app.services import actors, credits, jobs, projects
from tests.test_projects import new_ad

SCRIPT = {"actor_prompt": "", "lines": [{"text": "Asma3"}], "scenes": [{"type": "talking", "line": 0}]}


def _wait(pid):
    for _ in range(100):
        if projects.load(pid)["actor"]["st"] != "running":
            return
        time.sleep(0.05)


def test_the_default_actor_is_made_once_then_free(client, user):
    first = new_ad(client)
    client.put(f"/api/projects/{first['id']}/script", json=SCRIPT)
    assert client.post(f"/api/projects/{first['id']}/actor").status_code == 202
    _wait(first["id"])
    lib = [x for x in client.get("/api/actors").json() if x["shared"]]
    assert lib                                                       # it became (or was already) the shared default

    second = new_ad(client)
    client.put(f"/api/projects/{second['id']}/script", json=SCRIPT)
    before = credits.status(user["id"])["balance"]
    assert client.post(f"/api/projects/{second['id']}/actor").status_code == 202
    a = projects.load(second["id"])["actor"]
    assert a["image"] and a["st"] == "done" and a["from_actor"] == lib[0]["id"]   # at once…
    assert credits.status(user["id"])["balance"] == before                        # …and free
    assert client.get(f"/api/actors/{lib[0]['id']}/image").status_code == 200


def test_a_described_actor_is_kept_for_its_owner_only(client, user, second_user):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    client.post(f"/api/projects/{ad['id']}/actor", json={"description": "Photorealistic woman, 30, curly hair"})
    _wait(ad["id"])
    mine = [x for x in client.get("/api/actors").json() if x["mine"]]
    assert len(mine) == 1 and mine[0]["prompt"].startswith("Photorealistic woman")
    other = second_user()
    assert all(not x["mine"] for x in other.get("/api/actors").json())
    assert other.get(f"/api/actors/{mine[0]['id']}/image").status_code == 404     # not theirs to see
    assert other.delete(f"/api/actors/{mine[0]['id']}").status_code == 404

    second = new_ad(client)                                                     # reused in another ad, free
    client.put(f"/api/projects/{second['id']}/script", json=SCRIPT)
    before = credits.status(user["id"])["balance"]
    r = client.post(f"/api/projects/{second['id']}/actor/use", json={"actor_id": mine[0]["id"]})
    assert r.status_code == 200 and r.json()["actor"]["image"]
    assert credits.status(user["id"])["balance"] == before


def test_an_admin_offers_an_actor_to_every_account(client, user, second_user, monkeypatch):
    from app.infrastructure import config
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    client.post(f"/api/projects/{ad['id']}/actor", json={"description": "Photorealistic man, 40, grey beard"})
    _wait(ad["id"])
    mine = [x for x in client.get("/api/actors").json() if x["mine"]][0]
    assert client.post(f"/api/actors/{mine['id']}/share", json={"shared": True}).status_code == 403   # not an admin
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    assert client.post(f"/api/actors/{mine['id']}/share", json={"shared": True}).status_code == 200
    other = second_user()
    seen = [x for x in other.get("/api/actors").json() if x["id"] == mine["id"]]
    assert seen and seen[0]["shared"] and not seen[0]["mine"]
    assert other.get(f"/api/actors/{mine['id']}/image").status_code == 200
    client.post(f"/api/actors/{mine['id']}/share", json={"shared": False})
    assert not [x for x in other.get("/api/actors").json() if x["id"] == mine["id"]]


def _photo(tmp_path):
    from PIL import Image
    p = tmp_path / "me.jpg"
    Image.new("RGB", (1200, 1600), (120, 90, 70)).save(p)
    return p


def test_a_real_persons_photo_needs_their_consent_then_becomes_the_actor(client, user, tmp_path):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    url = f"/api/projects/{ad['id']}/actor/photo"
    with open(_photo(tmp_path), "rb") as f:
        assert client.post(url, files={"photo": ("me.jpg", f, "image/jpeg")}, data={"improve": "false"}).status_code == 403
    before = credits.status(user["id"])["balance"]
    with open(_photo(tmp_path), "rb") as f:
        r = client.post(url, files={"photo": ("me.jpg", f, "image/jpeg")}, data={"consent": "true", "improve": "false"})
    assert r.status_code == 202, r.text
    a = r.json()["actor"]
    assert a["image"] and a["from_actor"] and a["consent"]["user"] == user["id"]
    assert credits.status(user["id"])["balance"] == before                 # as it is: free
    from PIL import Image
    from app.services import projects
    w, h = Image.open(projects.pdir(ad["id"]) / a["image"]).size
    assert abs(w / h - 9 / 16) < 0.01                                         # cropped to the ad's shape
    mine = [x for x in client.get("/api/actors").json() if x["mine"]]
    assert any(x["id"] == a["from_actor"] for x in mine)                       # kept, private to the account


def test_a_real_persons_photo_improved_by_the_ai_is_paid_once(client, user, tmp_path):
    from app.infrastructure import config
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    before = credits.status(user["id"])["balance"]
    with open(_photo(tmp_path), "rb") as f:
        r = client.post(f"/api/projects/{ad['id']}/actor/photo", files={"photo": ("me.jpg", f, "image/jpeg")},
                        data={"consent": "true"})
    assert r.status_code == 202
    _wait(ad["id"])
    assert credits.status(user["id"])["balance"] == before - config.CREDITS_PER_SCENE_IMAGE


def test_a_new_actor_comes_with_faces_to_choose_from(client, user):
    from app.infrastructure import config
    from app.services import actors as lib
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    before = credits.status(user["id"])["balance"]
    client.post(f"/api/projects/{ad['id']}/actor", json={"description": "Photorealistic woman, 25, short hair"})
    _wait(ad["id"])
    a = client.get(f"/api/projects/{ad['id']}").json()["actor"]
    assert len(a["options"]) == config.ACTOR_IMAGE_OPTIONS and a["image"] == a["options"][0]
    assert credits.status(user["id"])["balance"] == before - credits.PRICE["image"] * config.ACTOR_IMAGE_OPTIONS
    r = client.post(f"/api/projects/{ad['id']}/actor/pick/2")
    assert r.status_code == 200 and r.json()["actor"]["image"] == a["options"][2]
    from app.services import projects
    kept = lib.file_for(user["id"], a["made"]).read_bytes()               # the library keeps the picked face
    assert kept == (projects.pdir(ad["id"]) / a["options"][2]).read_bytes()
    assert client.post(f"/api/projects/{ad['id']}/actor/pick/7").status_code == 404
