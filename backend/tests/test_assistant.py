"""The assistant (#54): the seller talks, the AI fills only the visible fields, changes land at once with an Undo,
anything paid is an offer to tap, and the chat is free with a daily limit."""
import json

from app.infrastructure import config
from app.repositories import usage
from app.services import assistant, llm, projects
from tests.test_projects import new_ad

SCRIPT = {"actor_prompt": "", "lines": [{"text": "Chouf hedha"}, {"text": "Baggy b 49 DT"}],
          "scenes": [{"type": "talking", "line": 0, "motion_prompt": "he smiles"},
                     {"type": "broll", "line": 1, "motion_prompt": "close-up of the fabric"}]}


def ask(client, pid, message, scene=None):
    return client.post(f"/api/projects/{pid}/assistant", json={"message": message, "scene": scene, "lang": "en"})


def test_it_asks_for_the_product_first_then_for_the_text(client, user):
    bare = client.post("/api/projects", json={}).json()["id"]
    r = ask(client, bare, "hello")
    assert r.status_code == 200 and "product photos" in r.json()["messages"][-1]["text"]
    pid = new_ad(client)["id"]
    m = ask(client, pid, "hello").json()["messages"][-1]
    assert m["role"] == "ai" and "Make the ad for me" in m["chips"] and not m["done"]
    text = "Chouf hedha el baggy, qmach mezyen w confort, soumou 49 DT barka, commandi tawa w ma tfawethech"
    m = ask(client, pid, text).json()["messages"][-1]
    assert m["offer"] == {"action": "plan", "text": text}               # cutting into scenes is paid: offered


def test_a_change_lands_at_once_on_the_selected_scene_and_can_be_undone(client, user):
    pid = new_ad(client)["id"]
    assert client.put(f"/api/projects/{pid}/script", json=SCRIPT).status_code == 200
    r = ask(client, pid, "on the beach at sunset", scene=2).json()
    m = r["messages"][-1]
    assert m["done"] == ["scenario:2"] and r["can_undo"]
    assert r["project"]["script"]["scenes"][1]["motion_prompt"] == "on the beach at sunset"
    assert r["project"]["script"]["scenes"][0]["motion_prompt"] == "he smiles"          # only what was asked
    assert m["offer"] == {"action": "picture", "scene": 2}                               # never made by itself
    r = client.post(f"/api/projects/{pid}/assistant/undo").json()
    assert r["project"]["script"]["scenes"][1]["motion_prompt"] == "close-up of the fabric" and not r["can_undo"]
    assert r["messages"][-1]["undone"]
    assert client.post(f"/api/projects/{pid}/assistant/undo").json()["detail"] == "nothing_to_undo"
    assert len(client.get(f"/api/projects/{pid}/assistant").json()["messages"]) == 2      # kept with the ad


def test_the_chat_is_free_with_a_daily_limit(client, user, monkeypatch):
    pid = new_ad(client)["id"]
    before = client.get("/api/account/credits").json()["balance"]
    monkeypatch.setattr(config, "ASSISTANT_DAILY", 2)
    assert ask(client, pid, "hi").status_code == 200 and ask(client, pid, "hi again").status_code == 200
    r = ask(client, pid, "and again")
    assert r.status_code == 400 and r.json()["detail"] == "assistant_limit"
    assert client.get("/api/account/credits").json()["balance"] == before


def test_only_changes_that_fit_are_applied():
    p = {"script": {**SCRIPT, "scenes": [dict(s) for s in SCRIPT["scenes"]]}, "format": "auto"}
    new, fmt, done = assistant.apply(p, [
        {"op": "set_words", "scene": 9, "text": "x"},                       # no scene 9
        {"op": "set_kind", "scene": 1, "value": "dance"},                   # not a kind
        {"op": "add_scene", "after": 1, "kind": "talking", "words": ""},    # a talking scene says something
        {"op": "set_prompt", "scene": 1, "text": "8k cinematic"},           # nothing hidden exists for it
        {"op": "set_kind_of_ad", "value": "try_on"},
        {"op": "add_scene", "after": 2, "kind": "broll", "scenario": "the logo up close"},
        {"op": "set_kind", "scene": 2, "value": "talking"},
    ])
    assert fmt == "try_on" and done == ["kind:try_on", "add:3", "kind:2"]
    assert [s["type"] for s in new["scenes"]] == ["talking", "talking", "broll"]
    assert new["scenes"][2]["motion_prompt"] == "the logo up close" and new["scenes"][2]["line"] is None
    one = {"script": {"lines": [{"text": "a"}], "scenes": [{"type": "talking", "line": 0}]}}
    assert assistant.apply(one, [{"op": "delete_scene", "scene": 1}])[2] == []        # an ad keeps one scene


def test_the_ai_answer_is_read_and_checked(client, user, monkeypatch):
    pid = new_ad(client)["id"]
    client.put(f"/api/projects/{pid}/script", json=SCRIPT)
    monkeypatch.setattr(config, "MOCK_MODE", False)
    seen = {}

    def fake(system, text, images=None, max_tokens=4000, model=None):
        seen["text"] = text
        return json.dumps({"reply": "Scene 1 is now in a cafe.", "chips": ["Nice", "Change again"],
                           "changes": [{"op": "set_scenario", "scene": 1, "text": "In a cafe, he smiles"}],
                           "offer": {"action": "clip", "scene": 7}}), {"prompt_tokens": 10, "completion_tokens": 5}, "r"
    monkeypatch.setattr(llm, "chat", fake)
    r = ask(client, pid, "put scene 1 in a cafe").json()
    m = r["messages"][-1]
    assert m["text"] == "Scene 1 is now in a cafe." and m["chips"] == ["Nice", "Change again"]
    assert m["offer"] is None                                                   # no scene 7: no offer
    assert r["project"]["script"]["scenes"][0]["motion_prompt"] == "In a cafe, he smiles"
    state = json.loads(seen["text"].split("STATE OF THE AD:\n")[1].split("\n\nTHE CHAT")[0])
    assert state["scenes"][1] == {"n": 2, "kind": "broll", "words": "Baggy b 49 DT", "scenario": "close-up of the fabric",
                                  "has_picture": False, "has_clip": False}       # only what the seller sees
    assert "image_prompt" not in seen["text"]
    assert any(u["step"] == "assistant" for u in usage.for_ad(pid))


def test_changes_that_would_break_the_ad_are_not_applied(client, user, monkeypatch):
    pid = new_ad(client)["id"]
    client.put(f"/api/projects/{pid}/script", json=SCRIPT)
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (json.dumps(
        {"reply": "ok", "changes": [{"op": "set_kind", "scene": 2, "value": "talking"},
                                    {"op": "set_words", "scene": 2, "text": "   "}]}), {}, "r"))
    r = ask(client, pid, "make scene 2 talk").json()
    # scene 2 becomes talking and keeps its words: valid. The empty words are skipped, never saved.
    assert r["project"]["script"]["scenes"][1]["type"] == "talking" and r["messages"][-1]["done"] == ["kind:2"]
    assert projects.load(pid)["script"]["lines"][1]["text"] == "Baggy b 49 DT"
