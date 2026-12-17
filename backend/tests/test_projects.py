import io

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

SCRIPT = {
    "actor_prompt": "A young Tunisian man",
    "lines": [{"text": "شفت السروال هذا؟"}, {"text": "بـ49 دينار برك!"}],
    "scenes": [
        {"type": "talking", "line": 0, "image_prompt": "street", "motion_prompt": "", "overlay": "", "duration": 3},
        {"type": "broll", "line": 1, "image_prompt": "product", "motion_prompt": "push in", "overlay": "49 DT", "duration": 3},
    ],
}


def png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), (20, 20, 20)).save(buf, "PNG")
    return buf.getvalue()


def new_ad(client, name="Test ad"):
    r = client.post("/api/projects", data={"name": name}, files=[("photos", ("p.png", png(), "image/png"))])
    assert r.status_code == 201, r.text
    return r.json()


def test_create_list_update_delete(client, user):
    ad = new_ad(client)
    assert len(ad["photos"]) == 1 and ad["owner_id"] == user["id"]
    assert [a["id"] for a in client.get("/api/projects").json()] == [ad["id"]]

    r = client.put(f"/api/projects/{ad['id']}", json={"brand": "Hares", "info": "baggy 49dt"})
    assert r.json()["brand"] == "Hares"

    assert client.get(f"/files/{ad['id']}/{ad['photos'][0]}").status_code == 200
    assert client.delete(f"/api/projects/{ad['id']}").status_code == 200
    assert client.get("/api/projects").json() == []


def test_script_is_validated(client, user):
    ad = new_ad(client)
    bad = {**SCRIPT, "scenes": [SCRIPT["scenes"][0]]}  # line 2 not used by any scene
    assert client.put(f"/api/projects/{ad['id']}/script", json=bad).status_code == 400
    r = client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    assert r.status_code == 200 and len(r.json()["script"]["scenes"]) == 2
    assert client.post(f"/api/projects/{ad['id']}/scenes/9/image").status_code == 404


def test_users_cannot_see_each_others_ads(client, user):
    ad = new_ad(client, "Private ad")
    other = TestClient(app)
    other.post("/api/auth/signup", json={"email": f"other-{ad['id']}@example.com", "password": "secret123", "accept_terms": True})
    assert other.get("/api/projects").json() == []
    assert other.get(f"/api/projects/{ad['id']}").status_code == 404
    assert other.get(f"/files/{ad['id']}/{ad['photos'][0]}").status_code == 404
    assert other.delete(f"/api/projects/{ad['id']}").status_code == 404
    assert client.get(f"/api/projects/{ad['id']}").status_code == 200


def test_project_json_is_never_served(client, user):
    ad = new_ad(client)
    assert client.get(f"/files/{ad['id']}/project.json").status_code == 404
    assert client.get(f"/files/{ad['id']}/../../data/choufly.db").status_code == 404


def test_list_shows_a_status_per_ad(client, user):
    from app.services import projects

    ad = new_ad(client)
    assert client.get("/api/projects").json()[0]["status"] == "draft"
    with projects.edit(ad["id"]) as p:
        p["actor"]["st"] = "error"
    assert client.get("/api/projects").json()[0]["status"] == "error"
    with projects.edit(ad["id"]) as p:
        p["actor"]["st"] = "running"
    assert client.get("/api/projects").json()[0]["status"] == "working"
    with projects.edit(ad["id"]) as p:              # an MP4 alone isn't "ready": the ad's parts are (decision 010)
        p["actor"]["st"] = "done"
        p["final"]["video"] = "final/ad.mp4"
    assert client.get("/api/projects").json()[0]["status"] == "draft"
    with projects.edit(ad["id"]) as p:              # every voice and clip made: it plays live and can be downloaded
        p["script"] = {"actor_prompt": "", "lines": [{"text": "a", "converted": "audio/a.mp3", "st": "done", "err": ""}],
                       "scenes": [{"type": "talking", "line": 0, "clip": "clips/a.mp4", "st_image": "done", "st_clip": "done", "err": ""}]}
    item = client.get("/api/projects").json()[0]
    assert item["status"] == "ready" and item["ready"] is True
    assert item["fresh"] is False                   # that MP4 was not made from this ad as it is now


def test_unnamed_ads_are_named_from_brand_and_product(client, user):
    ad = new_ad(client, name="Nouvelle pub")
    r = client.put(f"/api/projects/{ad['id']}", json={"brand": "Hares", "info": "baggy wa7dou b 49dt, compression b 39dt"})
    assert r.json()["name"] == "Hares · Baggy wa7dou"
    # still automatic: it follows the details
    r = client.put(f"/api/projects/{ad['id']}", json={"info": "Compression noire 39 DT"})
    assert r.json()["name"] == "Hares · Compression noire"
    # once the person types a name, it stays
    client.put(f"/api/projects/{ad['id']}", json={"name": "Promo Ramadan"})
    r = client.put(f"/api/projects/{ad['id']}", json={"brand": "Other"})
    assert r.json()["name"] == "Promo Ramadan"


def test_named_ads_are_never_renamed(client, user):
    ad = new_ad(client, name="Ma pub")
    r = client.put(f"/api/projects/{ad['id']}", json={"brand": "Hares", "info": "baggy 49dt"})
    assert r.json()["name"] == "Ma pub"


def test_product_name_stops_at_the_price():
    from app.services.projects import product_name

    assert product_name("سروال باجي بـ 49 دينار") == "سروال باجي"
    assert product_name("Pack 3 pièces à 99dt") == "Pack 3 pièces"
    assert product_name("49dt baggy") == ""


def test_list_gives_the_first_product_photo(client, user):
    ad = new_ad(client)
    assert client.get("/api/projects").json()[0]["photo"] == ad["photos"][0]


def test_ai_script_is_off_for_now(client, user):
    ad = new_ad(client)
    assert client.get("/api/config").json()["script_ai"] is False
    r = client.post(f"/api/projects/{ad['id']}/script/generate")
    assert r.status_code == 400 and r.json()["detail"] == "script_ai_off"


def test_the_ad_card_saves_the_story(client, user):
    """#50: the Ad card's story (a few sentences the AI wrote, changed by the seller) is saved with the ad."""
    ad = new_ad(client)
    r = client.put(f"/api/projects/{ad['id']}", json={"story": "Hares wears the pack and shows the price."})
    assert r.status_code == 200 and r.json()["story"] == "Hares wears the pack and shows the price."
    assert client.put(f"/api/projects/{ad['id']}", json={"story": "x" * 2001}).status_code == 422


def test_what_the_ad_is_for_is_saved_capped_and_names_an_untitled_ad(client, user):
    """#77: the Product card's "What is this ad for?" is saved with the ad (its info), capped by config."""
    from app.infrastructure import config
    from app.services import projects
    ad = new_ad(client, name=next(iter(projects.DEFAULT_NAMES)))
    r = client.put(f"/api/projects/{ad['id']}", json={"info": "Parfum Yasmine, a perfume in a glass bottle"})
    assert r.status_code == 200 and r.json()["info"] == "Parfum Yasmine, a perfume in a glass bottle"
    assert r.json()["name"] not in projects.DEFAULT_NAMES                  # an untitled ad takes a name from it
    too_long = "x" * (config.MAX_ABOUT_CHARS + 1)
    assert client.put(f"/api/projects/{ad['id']}", json={"info": too_long}).status_code == 422
    assert client.get("/api/config").json()["limits"]["about_chars"] == config.MAX_ABOUT_CHARS
