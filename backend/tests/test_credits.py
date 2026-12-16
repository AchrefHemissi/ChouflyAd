"""Credits: held before a step, spent if it succeeds, given back if it fails. Oldest-expiring packs first."""
import time

import pytest

from app.infrastructure import config
from app.repositories import credits as repo
from app.services import background, credits, jobs, projects
from app.services.errors import AppError
from tests.test_projects import SCRIPT, new_ad

T = config.TRIAL_CREDITS


def balance(client):
    return client.get("/api/account/credits").json()["balance"]


def test_new_accounts_get_the_trial(client, user):
    st = client.get("/api/account/credits").json()
    assert st["balance"] == config.TRIAL_CREDITS and st["ads_left"] == 0 and st["short_ad"]    # one of 15 s
    assert st["grants"][0]["pack"] == "essai" and st["grants"][0]["expires_at"] > time.time() + 360 * 86400


def test_a_successful_step_spends_its_credits(client, user):
    ad = new_ad(client)
    pid = ad["id"]
    h = credits.hold(pid, "actor image", 2)
    assert balance(client) == T - 2 and client.get("/api/account/credits").json()["held"] == 2
    credits.capture(h)
    assert balance(client) == T - 2
    view = client.get(f"/api/projects/{pid}").json()
    assert view["credits"]["spent"] == 2 and view["credits"]["steps"][0]["step"] == "actor image"


def test_a_failed_step_gives_its_credits_back(client, user):
    ad = new_ad(client)
    pid = ad["id"]

    def set_status(s, e):
        with projects.edit(pid) as p:
            p["actor"]["st"], p["actor"]["err"] = s, e

    def fail():
        raise AppError("provider_unavailable", service="fal.ai")

    h = credits.hold(pid, "actor image", 2)
    background.run(jobs._run(pid, "actor", set_status, fail, h))
    assert balance(client) == T
    assert repo.holds_for_ad(pid)[0]["status"] == "released"

    def crash():
        raise KeyError("bug")

    h = credits.hold(pid, "actor image", 2)
    background.run(jobs._run(pid, "actor", set_status, crash, h))
    assert balance(client) == T


def test_not_enough_credits_blocks_the_step_and_says_how_many(client, user):
    ad = new_ad(client)
    with pytest.raises(AppError) as e:
        credits.hold(ad["id"], "scene 1 clip", T + 50)
    assert e.value.code == "not_enough_credits" and e.value.params == {"need": T + 50, "have": T}
    assert balance(client) == T                    # nothing taken

    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    repo.add_grant(user["id"], "gift", "admin", 0, time.time() + 86400)
    with projects.edit(ad["id"]) as p:            # make every scene need a clip, with images already there
        for sc in p["script"]["scenes"]:
            sc["image"] = "images/x.jpg"
        for line in p["script"]["lines"]:
            line.update(converted="audio/x.mp3", duration=30.0)
    r = client.post(f"/api/projects/{ad['id']}/clips/all")   # 30 s talking (450) + 10 s shot (35) > the trial
    assert r.status_code == 402 and r.json()["detail"] == "not_enough_credits"
    assert r.json()["params"]["have"] == T and r.json()["params"]["need"] == 485
    assert balance(client) == T


def test_packs_that_expire_first_are_spent_first(client, user):
    ad = new_ad(client)
    soon = repo.add_grant(user["id"], "gift", "admin", 5, time.time() + 3600)
    h = credits.hold(ad["id"], "scene 1 image", 7)
    assert h["split"][0] == {"grant": soon["id"], "n": 5} and h["split"][1]["n"] == 2
    credits.release(h)
    assert balance(client) == T + 5


def test_expired_credits_do_not_count(client, user):
    repo.add_grant(user["id"], "gift", "admin", 50, time.time() - 1)
    assert balance(client) == T


def test_trial_credits_put_the_watermark_on_the_ad(client, user):
    ad = new_ad(client)
    credits.capture(credits.hold(ad["id"], "actor image", 2))
    assert projects.load(ad["id"])["watermark"] is True


def test_a_paid_pack_does_not_watermark(client, user):
    ad = new_ad(client)
    # spend the trial elsewhere first
    credits.capture(credits.hold(ad["id"], "trial use", T))
    credits.give_pack(user["id"], "starter")
    ad2 = new_ad(client)
    h = credits.hold(ad2["id"], "actor image", 2)
    assert h["trial"] == 0 and not projects.load(ad2["id"]).get("watermark")


def test_interrupted_steps_get_their_credits_back_at_startup(client, user):
    ad = new_ad(client)
    credits.hold(ad["id"], "scene 1 clip", 21)
    assert balance(client) == T - 21
    assert credits.release_open() == 1
    assert balance(client) == T


def test_clip_prices_follow_the_voice_length_and_the_quality():
    script = {"lines": [{"duration": 2.6, "converted": "a.mp3"}, {"duration": 7.0, "converted": "b.mp3"},
                        {"duration": 7.5, "converted": "c.mp3"}],
              "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "broll", "line": None, "duration": 3},
                         {"type": "broll", "line": 2}]}
    # HD: OmniHuman 1.5 takes any length, 15 credits a second with the lips redone (#95); Kling Turbo Pro 18 / 35
    assert credits.clip_price(script, 0, "hd") == 39          # 2.6 s × 15
    assert credits.clip_price(script, 1, "hd") == 35          # 7 s of voice: a 10-second shot (never slowed down)
    assert credits.clip_price(script, 2, "hd") == 18          # a silent 3-second shot: 5 seconds
    # Standard (720p): OmniHuman v2 bills at least 4 s, 12 credits a second; Kling Turbo Standard 11 / 21
    assert credits.clip_price(script, 0, "standard") == 48    # 2.6 s is billed as 4 × 12
    assert credits.clip_price(script, 1, "standard") == 21
    assert credits.clip_price(script, 2, "standard") == 11


def test_each_quality_makes_its_clips_with_its_own_models(client, user):
    from app.services import costs
    seen = []
    orig = costs.fal_call
    costs.fal_call = lambda pid, step, model, *a, **k: seen.append(model) or orig(pid, step, model, *a, **k)
    credits.give_pack(user["id"], "starter")          # HD needs a pack beyond the free trial
    try:
        for q in ("standard", "hd"):
            ad = new_ad(client)
            client.put(f"/api/projects/{ad['id']}", json={"quality": q})
            assert client.get(f"/api/projects/{ad['id']}").json()["quality"] == q
            r = client.put(f"/api/projects/{ad['id']}/script", json={"actor_prompt": "", "lines": [{"text": "l0"}],
                                                                   "scenes": [{"type": "broll", "line": 0}]})
            assert r.status_code == 200, r.text
            with projects.edit(ad["id"]) as p:
                p["script"]["scenes"][0]["image"] = "images/x.jpg"
            from app.services import generators, media
            media.placeholder_image(projects.pdir(ad["id"]) / "images" / "x.jpg", "x", (30, 30, 30))
            background.run(generators.make_scene_clip(ad["id"], projects.sid_at(projects.load(ad["id"]), 0)))
    finally:
        costs.fal_call = orig
    assert config.TIERS["standard"]["video"] in seen and config.TIERS["hd"]["video"] in seen

def test_admins_can_give_a_pack(client, user, monkeypatch):
    assert client.post(f"/api/admin/users/{user['id']}/packs", json={"pack": "agence"}).status_code == 403
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    r = client.post(f"/api/admin/users/{user['id']}/packs", json={"pack": "agence"})
    assert r.status_code == 200 and r.json()["balance"] == T + 3200
    assert client.post(f"/api/admin/users/{user['id']}/packs", json={"pack": "nope"}).json()["detail"] == "unknown_pack"


def test_give_pack_command(client, user, capsys):
    from app.presentation import cli

    assert cli.main(["give-pack", "--email", user["email"], "--pack", "agence"]) == 0
    assert "3200 credits" in capsys.readouterr().out
    assert balance(client) == T + 3200


def test_every_clip_is_priced_by_the_rule_and_the_site_promises_what_a_pack_really_makes():
    """Our cost / $0.02, rounded up; and "≈ N ads" on the home page is what the pack's credits can make."""
    import math
    import re
    from pathlib import Path
    lips = config.FAL_FALLBACK_PRICES["fal-ai/sync-lipsync/v3"][0]
    for q, film in (("standard", 0.105), ("hd", 0.16)):
        assert credits.CLIP_PRICE[q]["talking_per_sec"] == math.ceil((film + lips) / 0.02)

    def ad(q, talking, shots):
        script = {"lines": [{"duration": 5, "converted": "x"}] * (talking + shots),
                  "scenes": [{"type": "talking" if k < talking else "broll", "line": k} for k in range(talking + shots)]}
        return (sum(credits.clip_price(script, j, q) for j in range(talking + shots)) + talking + shots
                + config.CREDITS_PER_SCENE_IMAGE * (1 + shots))                        # voices; one picture shared by the talking scenes
    assert ad("standard", 3, 2) <= credits.CREDITS_PER_AD < ad("hd", 3, 2) <= 280
    assert ad("standard", 2, 1) <= credits.CREDITS_PER_SHORT_AD <= config.TRIAL_CREDITS      # the trial makes a whole one
    texts = (Path(__file__).resolve().parents[2] / "frontend/src/lib/texts.ts").read_text(encoding="utf-8")
    for pack in ("starter", "pro", "agence"):
        n = credits.PACKS[pack]["credits"] // credits.CREDITS_PER_AD
        said = re.findall(rf'lp_ads_{pack}: "≈ ([^"]+)"', texts)
        assert len(said) == 3 and all(x.startswith(f"{n} ") or (n == 2 and x.startswith("إعلانان")) for x in said), (pack, n, said)


def test_homepage_prices_match_the_packs():
    import re
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    plan = re.compile(r'data-i18n="pack_(\w+)"></h3>\s*<p class="plan-price">(.*?)</p>\s*<p class="plan-cr"><b>([\d ]+)</b>')
    for page in (repo / "frontend" / "index.html",):
        html = page.read_text(encoding="utf-8")
        shown = {m.group(1): (m.group(2).strip(), int(m.group(3).replace(" ", ""))) for m in plan.finditer(html)}
        assert set(shown) == set(credits.PACKS), page
        for pack, spec in credits.PACKS.items():
            price, n = shown[pack]
            assert n == spec["credits"], (page, pack)
            assert price == f'{spec["price_tnd"]} TND' or (spec["price_tnd"] == 0 and "lp_free" in price), (page, pack)


def test_usage_lists_credits_per_ad_and_this_month(client, user):
    a1, a2 = new_ad(client, "Baggy"), new_ad(client, "Compression")
    credits.capture(credits.hold(a1["id"], "actor image", 2))
    credits.capture(credits.hold(a1["id"], "scene 1 clip", 21))
    credits.capture(credits.hold(a2["id"], "actor image", 2))
    credits.release(credits.hold(a2["id"], "scene 1 clip", 21))          # failed: not counted
    u = client.get("/api/account/usage").json()
    assert u["used_month"] == 25 and u["used_total"] == 25 and u["balance"] == T - 25
    assert {a["name"]: a["credits"] for a in u["per_ad"]} == {"Baggy": 23, "Compression": 2}
    client.delete(f"/api/projects/{a2['id']}")
    gone = next(a for a in client.get("/api/account/usage").json()["per_ad"] if a["ad_id"] == a2["id"])
    assert gone["deleted"] is True and gone["credits"] == 2


def test_the_free_trial_makes_standard_videos_and_a_pack_opens_hd(client, user):
    ad = new_ad(client)
    v = client.get(f"/api/projects/{ad['id']}").json()
    assert v["hd_ok"] is False and v["quality"] == "standard"           # whatever the default, the trial is 720p
    r = client.put(f"/api/projects/{ad['id']}", json={"quality": "hd"})
    assert r.status_code == 403 and r.json()["detail"] == "hd_paid_only"
    credits.give_pack(user["id"], "starter")
    assert client.put(f"/api/projects/{ad['id']}", json={"quality": "hd"}).status_code == 200
    v = client.get(f"/api/projects/{ad['id']}").json()
    assert v["hd_ok"] is True and v["quality"] == "hd"
