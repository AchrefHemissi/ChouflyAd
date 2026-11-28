"""Credits: held before a step, spent if it succeeds, given back if it fails. Oldest-expiring packs first."""
import time

import pytest

from app.infrastructure import config
from app.repositories import credits as repo
from app.services import credits, jobs, projects
from app.services.errors import AppError
from tests.test_projects import SCRIPT, new_ad


def balance(client):
    return client.get("/api/account/credits").json()["balance"]


def test_new_accounts_get_the_trial(client, user):
    st = client.get("/api/account/credits").json()
    assert st["balance"] == config.TRIAL_CREDITS and st["ads_left"] == 1
    assert st["grants"][0]["pack"] == "essai" and st["grants"][0]["expires_at"] > time.time() + 360 * 86400


def test_a_successful_step_spends_its_credits(client, user):
    ad = new_ad(client)
    pid = ad["id"]
    h = credits.hold(pid, "actor image", 2)
    assert balance(client) == 98 and client.get("/api/account/credits").json()["held"] == 2
    credits.capture(h)
    assert balance(client) == 98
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
    jobs._run(pid, "actor", set_status, fail, h)
    assert balance(client) == 100
    assert repo.holds_for_ad(pid)[0]["status"] == "released"

    def crash():
        raise KeyError("bug")

    h = credits.hold(pid, "actor image", 2)
    jobs._run(pid, "actor", set_status, crash, h)
    assert balance(client) == 100


def test_not_enough_credits_blocks_the_step_and_says_how_many(client, user):
    ad = new_ad(client)
    with pytest.raises(AppError) as e:
        credits.hold(ad["id"], "scene 1 clip", 150)
    assert e.value.code == "not_enough_credits" and e.value.params == {"need": 150, "have": 100}
    assert balance(client) == 100                    # nothing taken

    client.put(f"/api/projects/{ad['id']}/script", json=SCRIPT)
    repo.add_grant(user["id"], "gift", "admin", 0, time.time() + 86400)
    with projects.edit(ad["id"]) as p:            # make every scene need a clip, with images already there
        for sc in p["script"]["scenes"]:
            sc["image"] = "images/x.jpg"
        for line in p["script"]["lines"]:
            line.update(converted="audio/x.mp3", duration=20.0)
    r = client.post(f"/api/projects/{ad['id']}/clips/all")   # 20 s talking (140) + 10 s shot (35) > 100
    assert r.status_code == 402 and r.json()["detail"] == "not_enough_credits"
    assert r.json()["params"]["have"] == 100 and r.json()["params"]["need"] == 175
    assert balance(client) == 100


def test_packs_that_expire_first_are_spent_first(client, user):
    ad = new_ad(client)
    soon = repo.add_grant(user["id"], "gift", "admin", 5, time.time() + 3600)
    h = credits.hold(ad["id"], "scene 1 image", 7)
    assert h["split"][0] == {"grant": soon["id"], "n": 5} and h["split"][1]["n"] == 2
    credits.release(h)
    assert balance(client) == 105


def test_expired_credits_do_not_count(client, user):
    repo.add_grant(user["id"], "gift", "admin", 50, time.time() - 1)
    assert balance(client) == 100


def test_trial_credits_put_the_watermark_on_the_ad(client, user):
    ad = new_ad(client)
    credits.capture(credits.hold(ad["id"], "actor image", 2))
    assert projects.load(ad["id"])["watermark"] is True


def test_a_paid_pack_does_not_watermark(client, user):
    ad = new_ad(client)
    # spend the trial elsewhere first
    credits.capture(credits.hold(ad["id"], "trial use", 100))
    credits.give_pack(user["id"], "starter")
    ad2 = new_ad(client)
    h = credits.hold(ad2["id"], "actor image", 2)
    assert h["trial"] == 0 and not projects.load(ad2["id"]).get("watermark")


def test_interrupted_steps_get_their_credits_back_at_startup(client, user):
    ad = new_ad(client)
    credits.hold(ad["id"], "scene 1 clip", 21)
    assert balance(client) == 79
    assert credits.release_open() == 1
    assert balance(client) == 100


def test_clip_prices_follow_the_voice_length():
    script = {"lines": [{"duration": 2.6, "converted": "a.mp3"}, {"duration": 7.0, "converted": "b.mp3"}],
              "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}, {"type": "broll", "line": None, "duration": 3}]}
    assert credits.clip_price(script, 0) == 19       # ceil(2.6 × 7)
    assert credits.clip_price(script, 1) == 35       # covers 7 s -> a 10-second shot
    assert credits.clip_price(script, 2) == 18


def test_admins_can_give_a_pack(client, user, monkeypatch):
    assert client.post(f"/api/admin/users/{user['id']}/packs", json={"pack": "agence"}).status_code == 403
    monkeypatch.setattr(config, "ADMIN_EMAILS", {user["email"].lower()})
    r = client.post(f"/api/admin/users/{user['id']}/packs", json={"pack": "agence"})
    assert r.status_code == 200 and r.json()["balance"] == 2100
    assert client.post(f"/api/admin/users/{user['id']}/packs", json={"pack": "nope"}).json()["detail"] == "unknown_pack"


def test_give_pack_command(client, user, capsys):
    from app.presentation import cli

    assert cli.main(["give-pack", "--email", user["email"], "--pack", "agence"]) == 0
    assert "2000 credits" in capsys.readouterr().out
    assert balance(client) == 2100


def test_homepage_prices_match_the_packs():
    import re
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(encoding="utf-8")
    plan = re.compile(r'data-i18n="pack_(\w+)"></h3>\s*<p class="plan-price">(.*?)</p>\s*<p class="plan-cr"><b>([\d ]+)</b>')
    shown = {m.group(1): (m.group(2).strip(), int(m.group(3).replace(" ", ""))) for m in plan.finditer(html)}
    assert set(shown) == set(credits.PACKS)
    for pack, spec in credits.PACKS.items():
        price, n = shown[pack]
        assert n == spec["credits"], pack
        assert price == f'{spec["price_tnd"]} TND' or (spec["price_tnd"] == 0 and "lp_free" in price), pack
