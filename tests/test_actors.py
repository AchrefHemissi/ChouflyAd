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
