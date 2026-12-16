"""What each AI call costs us is recorded the moment it finishes, from what the provider reports."""
import pytest

from app.infrastructure import config
from app.services import background, costs, generators, projects
from tests.aio import aio
from tests.test_projects import SCRIPT, new_ad


class FakeResponse:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


@pytest.fixture
def admin(user, monkeypatch):
    """The logged-in user is an admin: only admins see our provider costs."""
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    return user


@pytest.fixture
def live(monkeypatch):
    """Live mode with a fal key, without calling anyone: prices and answers are faked per test."""
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "FAL_KEY", "test-key")

    def no_network(*a, **k):
        raise ConnectionError("tests never call the real providers")

    monkeypatch.setattr(costs.requests, "get", no_network)
    costs._prices.clear()
    yield
    costs._prices.clear()


def test_fal_price_comes_from_fals_api_and_is_cached(live, monkeypatch):
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(params)
        return FakeResponse({"prices": [{"endpoint_id": params["endpoint_id"], "unit_price": 0.12, "unit": "seconds", "currency": "USD"}]})

    monkeypatch.setattr(costs.requests, "get", fake_get)
    assert costs.fal_price("fal-ai/bytedance/omnihuman") == (0.12, "second", "fal-api")
    assert costs.fal_price("fal-ai/bytedance/omnihuman")[2] == "fal-api" and len(calls) == 1   # cached


def test_fal_price_falls_back_to_config_when_fal_is_unreachable(live, monkeypatch):
    def down(*a, **k):
        raise ConnectionError("down")

    monkeypatch.setattr(costs.requests, "get", down)
    assert costs.fal_price(config.FAL_LIPSYNC_MODEL) == (0.16, "second", "config")


def test_each_call_is_recorded_for_the_ads_owner(client, user, admin, live, monkeypatch):
    monkeypatch.setattr(costs, "fal_price", lambda e: (0.039, "image", "fal-api") if "banana" in e else (0.14, "second", "fal-api"))
    ad = new_ad(client)
    pid = ad["id"]
    img = costs.fal_call(pid, "scene 1 image", config.FAL_EDIT_MODEL, "req-img", images=1)
    clip = costs.fal_call(pid, "scene 1 lip sync", config.FAL_LIPSYNC_MODEL, "req-clip", seconds=3.2)
    assert img["user_id"] == user["id"] and img["request_id"] == "req-img" and img["cost_usd"] == pytest.approx(0.039)
    assert clip["quantity"] == pytest.approx(3.2) and clip["cost_usd"] == pytest.approx(0.448)
    assert img["status"] == "measured"

    view = client.get(f"/api/projects/{pid}").json()
    assert view["total_usd"] == pytest.approx(0.487, abs=1e-4)
    assert [c["step"] for c in view["costs"]] == ["scene 1 image", "scene 1 lip sync"]


def test_elevenlabs_uses_the_credits_it_reports(client, user, live):
    ad = new_ad(client)
    with_credits = costs.elevenlabs_call(ad["id"], "voice line 1", 3.0, credits=50, request_id="el-1")
    assert with_credits["unit"] == "credit" and with_credits["cost_usd"] == pytest.approx(50 * 0.12 / 1000)
    by_length = costs.elevenlabs_call(ad["id"], "voice line 2", 3.0)
    assert by_length["unit"] == "second" and by_length["cost_usd"] == pytest.approx(3 * 0.12 / 60)


def test_text_ai_cost_is_what_openrouter_reports(client, user, live):
    ad = new_ad(client)
    row = costs.llm_call(ad["id"], "plan", {"prompt_tokens": 8000, "completion_tokens": 1500, "cost": 0.031}, "gen-1")
    assert row["cost_usd"] == pytest.approx(0.031) and row["provider"] == "openrouter"
    assert row["detail"]["input_tokens"] == 8000 and row["request_id"] == "gen-1"


def test_text_ai_cost_falls_back_to_the_token_price(client, user, live):
    ad = new_ad(client)
    row = costs.llm_call(ad["id"], "plan", {"prompt_tokens": 8000, "completion_tokens": 1500})
    assert row["cost_usd"] == pytest.approx(8000 * 2e-6 + 1500 * 10e-6)


def test_test_mode_records_but_charges_nothing(client, user, admin):
    ad = new_ad(client)
    row = costs.fal_call(ad["id"], "actor image", config.FAL_IMAGE_MODEL, None, images=1)
    picture = config.FAL_FALLBACK_PRICES[config.FAL_IMAGE_MODEL][0]                   # Nano Banana 3 at 2K: ≈ $0.08
    assert row["status"] == "test" and row["cost_usd"] == pytest.approx(picture)
    assert client.get(f"/api/projects/{ad['id']}").json()["total_usd"] == 0


def test_a_real_fal_step_records_fals_request_id(client, user, live, monkeypatch):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    monkeypatch.setattr(costs, "fal_price", lambda e: (0.039, "image", "fal-api"))
    monkeypatch.setattr(generators, "_fal", aio(lambda model, args, pid="", slot="": ({"images": [{"url": "https://x/a.jpg"}]}, "fal-req-42")))
    monkeypatch.setattr(generators, "_download", aio(lambda url, dst, tries=3: dst.write_bytes(b"jpg") or dst))
    background.run(generators.make_actor(ad["id"]))
    rows = costs.repo.for_ad(ad["id"])
    assert rows[-1]["request_id"] == "fal-req-42" and rows[-1]["step"] == "actor image" and rows[-1]["user_id"] == user["id"]


def test_the_charge_is_kept_even_if_the_download_fails(client, user, live, monkeypatch):
    ad = new_ad(client)
    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    monkeypatch.setattr(costs, "fal_price", lambda e: (0.039, "image", "fal-api"))
    monkeypatch.setattr(generators, "_fal", aio(lambda model, args, pid="", slot="": ({"images": [{"url": "https://x/a.jpg"}]}, "fal-req-7")))

    def broken(url, dst, tries=3):
        raise ConnectionError("download cut")

    monkeypatch.setattr(generators, "_download", aio(broken))
    with pytest.raises(ConnectionError):
        background.run(generators.make_actor(ad["id"]))
    assert costs.repo.for_ad(ad["id"])[-1]["request_id"] == "fal-req-7"


def test_fal_billing_records_confirm_our_lines(client, user, admin, live, monkeypatch):
    ad = new_ad(client)
    monkeypatch.setattr(costs, "fal_price", lambda e: (0.14, "second", "fal-api"))
    costs.fal_call(ad["id"], "scene 1 lip sync", config.FAL_LIPSYNC_MODEL, "r-ok", seconds=3.0)
    costs.fal_call(ad["id"], "scene 2 lip sync", config.FAL_LIPSYNC_MODEL, "r-diff", seconds=3.0)
    events = [{"request_id": "r-ok", "cost_total": 0.42}, {"request_id": "r-diff", "cost_total": 0.56},
              {"request_id": "someone-else", "cost_total": 1.0}]
    monkeypatch.setattr(costs.requests, "get", lambda *a, **k: FakeResponse({"billing_events": events, "next_cursor": None}))
    r = costs.confirm_fal()
    assert r["confirmed"] == 2 and [d["request_id"] for d in r["differences"]] == ["r-diff"]
    view = client.get(f"/api/projects/{ad['id']}").json()
    assert view["total_usd"] == pytest.approx(0.98)          # fal's own figures win
    assert {c["status"] for c in view["costs"]} == {"confirmed"}


def test_costs_stay_after_the_ad_and_the_account_are_deleted(client, user, live):
    ad = new_ad(client)
    costs.fal_call(ad["id"], "actor image", config.FAL_IMAGE_MODEL, "r-1", images=1)
    client.delete(f"/api/projects/{ad['id']}")
    assert len(costs.repo.for_ad(ad["id"])) == 1
    client.request("DELETE", "/api/account", json={"password": user["password"]})
    rows = costs.repo.for_ad(ad["id"])
    assert len(rows) == 1 and rows[0]["user_id"] is None and rows[0]["cost_usd"] > 0


def test_only_admins_see_the_cost_page(client, user, monkeypatch):
    assert client.get("/api/admin/costs").status_code == 403
    assert client.get("/api/auth/gate/admin").status_code == 403   # the /admin page sends them to /app
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    ad = new_ad(client)
    costs.fal_call(ad["id"], "actor image", config.FAL_IMAGE_MODEL, None, images=1)
    r = client.get("/api/admin/costs?days=1")
    assert r.status_code == 200
    me = next(u for u in r.json()["users"] if u["user_id"] == user["id"])
    assert me["calls"] == 1 and me["test_usd"] == pytest.approx(config.FAL_FALLBACK_PRICES[config.FAL_IMAGE_MODEL][0])
    assert client.get("/api/auth/gate/admin").status_code == 204
    assert client.get("/api/auth/me").json()["is_admin"] is True


def test_clients_never_see_our_costs(client, user, live, monkeypatch):
    monkeypatch.setattr(costs, "fal_price", lambda e: (0.039, "image", "fal-api"))
    ad = new_ad(client)
    costs.fal_call(ad["id"], "actor image", config.FAL_IMAGE_MODEL, "r-1", images=1)
    view = client.get(f"/api/projects/{ad['id']}").json()
    assert "costs" not in view and "total_usd" not in view and "total_tnd" not in view


def test_a_model_billed_by_tokens_records_the_cost_fal_reported(client, user, monkeypatch):
    """Nano Banana 3 is billed by tokens: fal's price list says "$1 per unit", which can't be multiplied by images.
    The cost fal puts in its answer is recorded instead."""
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(costs, "fal_price", lambda e: (1.0, "unit", "fal-api"))
    ad = new_ad(client)
    row = costs.fal_call(ad["id"], "scene 1 image", "google/nano-banana-3/edit", "r-9", images=2, billed=0.1214)
    assert row["cost_usd"] == pytest.approx(0.1214) and row["detail"]["price_source"] == "fal-answer"
    assert generators._billed({"images": [], "usage": {"cost": 0.0413468}}) == pytest.approx(0.0413468)
    assert generators._billed({"images": []}) is None                       # older models: the price list, as before


def test_pictures_are_made_at_2k_with_nano_banana_3():
    assert config.FAL_EDIT_MODEL == "google/nano-banana-3/edit" and config.FAL_EDIT_EXTRA["resolution"] == "2K"
    assert config.FAL_EDIT_EXTRA["aspect_ratio"] == "9:16" and config.CREDITS_PER_SCENE_IMAGE == 4
    assert config._picture_model("fal-ai/nano-banana-pro/edit") == {"extra": {"resolution": "1K"}, "usd": 0.15, "credits": 8}


def test_heygen_is_sold_in_fals_own_units_and_still_counted_by_the_second(monkeypatch):
    """#78: fal lists "0.05 per units" (2 units a second at 1080p): a 4 s clip was written down as $0.05."""
    monkeypatch.setattr(config, "FAL_KEY", "k")
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setitem(config.FAL_FALLBACK_PRICES, "heygen/avatar-6/image-to-video", (config._lip_price("heygen/avatar-6/image-to-video"), "second"))
    costs._prices.clear()

    class Answer:
        def raise_for_status(self): ...
        def json(self): return {"prices": [{"endpoint_id": "heygen/avatar-6/image-to-video", "unit_price": 0.05, "unit": "units"}]}
    monkeypatch.setattr(costs.requests, "get", lambda *a, **k: Answer())
    assert costs.fal_price("heygen/avatar-6/image-to-video")[:2] == (0.10, "second")
    costs._prices.clear()


def test_each_talking_model_gets_the_direction_under_its_own_name():
    assert (config.TIERS["hd"]["lipsync"], config.TIERS["standard"]["lipsync"]) == ("fal-ai/bytedance/omnihuman/v1.5", "bytedance/omnihuman/v2")
    assert config.lipsync_prompt("heygen/avatar-6/image-to-video") == "motion_prompt"
    assert config.lipsync_prompt("bytedance/omnihuman/v2") == "prompt"


def test_a_model_sold_by_the_minute_is_counted_by_the_second(monkeypatch):
    """#95: Sync 3 is "8 per minutes"."""
    monkeypatch.setattr(config, "FAL_KEY", "k")
    monkeypatch.setattr(config, "MOCK_MODE", False)
    costs._prices.clear()

    class Answer:
        def raise_for_status(self): ...
        def json(self): return {"prices": [{"endpoint_id": "fal-ai/sync-lipsync/v3", "unit_price": 8, "unit": "minutes"}]}
    monkeypatch.setattr(costs.requests, "get", lambda *a, **k: Answer())
    price, unit, _ = costs.fal_price("fal-ai/sync-lipsync/v3")
    assert (round(price, 4), unit) == (0.1333, "second")
    costs._prices.clear()
