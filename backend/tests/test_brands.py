"""Brands: name, description and logo, private to the account, shown on the end card."""
from PIL import Image

from app.services import assemble, brands
from tests.test_projects import new_ad


def _logo(tmp_path):
    p = tmp_path / "logo.png"
    Image.new("RGBA", (400, 200), (200, 30, 30, 255)).save(p)
    return p


def test_a_brand_is_made_picked_for_an_ad_and_private(client, user, second_user, tmp_path):
    with open(_logo(tmp_path), "rb") as f:
        r = client.post("/api/brands", data={"name": "Hares", "description": "streetwear, fun tone"},
                        files={"logo": ("logo.png", f, "image/png")})
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["has_logo"] and client.get(f"/api/brands/{b['id']}/logo").status_code == 200
    assert client.post("/api/brands", data={"name": "  "}).status_code == 400
    ad = new_ad(client)
    v = client.put(f"/api/projects/{ad['id']}", json={"brand_id": b["id"]}).json()
    assert v["brand_id"] == b["id"] and v["brand"] == "Hares"
    other = second_user()
    assert other.get("/api/brands").json() == []
    assert other.get(f"/api/brands/{b['id']}/logo").status_code == 404
    theirs = other.post("/api/projects", data={"name": "x", "brand": "", "info": ""}).json()
    assert other.put(f"/api/projects/{theirs['id']}", json={"brand_id": b["id"]}).status_code == 404   # not theirs


def test_the_end_card_shows_the_logo(tmp_path):
    still = tmp_path / "still.png"
    Image.new("RGB", (720, 1280), (40, 60, 80)).save(still)
    with_logo = assemble.end_card_png(still, "Hares", "Commandi tawa", tmp_path / "a.png", "99 DT", _logo(tmp_path))
    plain = assemble.end_card_png(still, "Hares", "Commandi tawa", tmp_path / "b.png", "99 DT")
    a, b = Image.open(with_logo).convert("RGB"), Image.open(plain).convert("RGB")
    w, h = a.size
    red = sum(1 for x in range(0, w, 8) for y in range(0, int(h * 0.46), 8) if a.getpixel((x, y))[0] > 180 and a.getpixel((x, y))[1] < 80)
    assert red > 50 and a.tobytes() != b.tobytes()


def test_the_scenario_reads_the_brand_description(client, user, monkeypatch):
    from app.infrastructure import config
    from app.services import jobs, scenario
    b = client.post("/api/brands", data={"name": "Hares", "description": "streetwear for young Tunisians"}).json()
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}", json={"brand_id": b["id"]})
    seen = {}
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(scenario.llm, "chat", lambda system, text, *a, **k: (
        seen.update(text=text) or '{"blocks": [{"first": 0, "last": 9, "type": "talking"}]}', {}, "g"))
    monkeypatch.setattr(scenario.costs, "llm_call", lambda *a, **k: None)
    jobs.plan(ad["id"], "Asma3 hedhy w 9oli chrayek")
    assert "About the brand: streetwear for young Tunisians" in seen["text"]
