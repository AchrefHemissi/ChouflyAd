"""Your own text, pasted at once, cut into lines and scenes."""
from app.services.script_writer import seconds, split_text

ONE_PARAGRAPH = ("Asma3 hedhy w 9oli chrayek ; baggy wa7dou b 49dt , compression polyamide lycra fi nos yed b 39dt "
                 "w yed kemla b 43dt . Ema riit ki tekhohom el 3 , Hares te7sebhomlek b 99dt brojla blech flous 3ibara , "
                 "w ki tekhou zouz , Hares te7sebhomlk b 79dt . Enzel taw 3adi commande rahou kemeya ma7douda .")


def test_a_paragraph_is_cut_into_short_lines_with_one_scene_each():
    s = split_text(ONE_PARAGRAPH)
    assert s["lines"][0]["text"] == "Asma3 hedhy w 9oli chrayek"          # the hook stays alone
    assert all(seconds(l["text"]) <= 7.0 for l in s["lines"])
    assert [sc["line"] for sc in s["scenes"]] == list(range(len(s["lines"])))
    assert s["scenes"][0]["type"] == "talking" and s["scenes"][-1]["type"] == "talking"
    assert "broll" in {sc["type"] for sc in s["scenes"]}
    assert not any(" ," in l["text"] for l in s["lines"])                # "49dt ," tidied to "49dt,"


def test_prices_go_on_screen():
    s = split_text(ONE_PARAGRAPH)
    overlays = [sc["overlay"] for sc in s["scenes"]]
    assert any("39 DT · 43 DT" in o for o in overlays) and any("99 DT" in o for o in overlays)


def test_the_persons_own_line_breaks_are_kept():
    text = "Asma3 hedhy w 9oli chrayek!\nTekhouhom el 3? 99 DT.\nEnzel taw 3adi commande!"
    s = split_text(text)
    assert [l["text"] for l in s["lines"]] == ["Asma3 hedhy w 9oli chrayek!", "Tekhouhom el 3? 99 DT.",
                                               "Enzel taw 3adi commande!"]


def test_the_split_passes_the_script_rules(client, user):
    from app.services import script_writer
    from tests.test_projects import new_ad
    ad = new_ad(client)
    r = client.post(f"/api/projects/{ad['id']}/script/split", json={"text": ONE_PARAGRAPH})
    assert r.status_code == 200, r.text
    script_writer.validate(r.json())
    body = {k: r.json()[k] for k in ("actor_prompt", "lines", "scenes")}
    assert client.put(f"/api/projects/{ad['id']}/script", json=body).status_code == 200


def test_long_scenes_mean_fewer_lines_and_never_over_ten_seconds():
    short, long = split_text(ONE_PARAGRAPH), split_text(ONE_PARAGRAPH, "long")
    assert len(long["lines"]) < len(short["lines"])
    assert all(seconds(l["text"]) <= 10.0 for l in long["lines"])
