"""The assistant (#54): the seller talks, the AI learns the idea or speech and the length, makes the scenes and fills
only the visible fields; changes land at once with an Undo, pictures and clips are an offer to tap, and the chat is
free with a daily limit."""
import json

from app.infrastructure import config
from app.repositories import usage
from app.services import assistant, llm, projects, prompts
from tests.test_projects import new_ad

SCRIPT = {"actor_prompt": "", "lines": [{"text": "Chouf hedha"}, {"text": "Baggy b 49 DT"}],
          "scenes": [{"type": "talking", "line": 0, "motion_prompt": "he smiles"},
                     {"type": "broll", "line": 1, "motion_prompt": "close-up of the fabric"}]}


def ask(client, pid, message):
    return client.post(f"/api/projects/{pid}/assistant", json={"message": message, "lang": "en"})


def test_from_scratch_it_asks_the_length_then_makes_the_scenes_and_undo_puts_back_nothing(client, user):
    bare = client.post("/api/projects", json={}).json()["id"]
    r = ask(client, bare, "hello")
    assert r.status_code == 200 and "product photos" in r.json()["messages"][-1]["text"]
    pid = new_ad(client)["id"]
    m = ask(client, pid, "hello").json()["messages"][-1]
    assert m["role"] == "ai" and "30 s" in m["chips"] and not m["done"]              # the length is missing
    speech = "Chouf hedha el baggy. Qmach mezyen w confort. Soumou 49 DT barka. Commandi tawa w ma tfawethech!"
    r = ask(client, pid, f"30 seconds please. {speech}").json()
    m, P = r["messages"][-1], r["project"]
    assert m["done"] == ["length:30", "scenes:5"] and P["length"] == 30
    assert [l["text"] for l in P["script"]["lines"]][1:] == ["Chouf hedha el baggy.", "Qmach mezyen w confort.",
                                                          "Soumou 49 DT barka.", "Commandi tawa w ma tfawethech!"]
    assert m["offer"] == {"action": "pictures"}                                      # pictures: asked, never made
    r = client.post(f"/api/projects/{pid}/assistant/undo").json()
    assert not r["project"]["script"]["scenes"] and "length" not in r["project"]       # back to nothing


def test_a_change_lands_at_once_and_can_be_undone(client, user):
    pid = new_ad(client)["id"]
    assert client.put(f"/api/projects/{pid}/script", json=SCRIPT).status_code == 200
    r = ask(client, pid, "on the beach at sunset").json()
    m = r["messages"][-1]
    assert m["done"] == ["scenario:1"] and r["can_undo"]
    assert r["project"]["script"]["scenes"][0]["motion_prompt"] == "on the beach at sunset"
    assert r["project"]["script"]["scenes"][1]["motion_prompt"] == "close-up of the fabric"   # only what was asked
    assert m["offer"] == {"action": "picture", "scene": 1}                               # never made by itself
    r = client.post(f"/api/projects/{pid}/assistant/undo").json()
    assert r["project"]["script"]["scenes"][0]["motion_prompt"] == "he smiles" and not r["can_undo"]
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
    new, details, done = assistant.apply(p, [
        {"op": "set_words", "scene": 9, "text": "x"},                       # no scene 9
        {"op": "set_kind", "scene": 1, "value": "dance"},                   # not a kind
        {"op": "add_scene", "after": 1, "kind": "talking", "words": ""},    # a talking scene says something
        {"op": "set_prompt", "scene": 1, "text": "8k cinematic"},           # nothing hidden exists for it
        {"op": "set_length", "value": 45},                                  # 15, 30 or 60 only
        {"op": "set_kind_of_ad", "value": "try_on"},
        {"op": "add_scene", "after": 2, "kind": "broll", "scenario": "the logo up close", "note": "logo sharp"},
        {"op": "set_kind", "scene": 2, "value": "talking"},
        {"op": "set_note", "scene": 1, "text": "the red version"},
    ])
    assert details == {"format": "try_on"} and done == ["kind:try_on", "add:3", "kind:2", "note:1"]
    assert [s["type"] for s in new["scenes"]] == ["talking", "talking", "broll"]
    assert new["scenes"][2]["motion_prompt"] == "the logo up close" and new["scenes"][2]["line"] is None
    assert new["scenes"][2]["note"] == "logo sharp" and new["scenes"][0]["note"] == "the red version"
    one = {"script": {"lines": [{"text": "a"}], "scenes": [{"type": "talking", "line": 0}]}}
    assert assistant.apply(one, [{"op": "delete_scene", "scene": 1}])[2] == []        # an ad keeps one scene
    paid = {"script": {"lines": [{"text": "a"}], "scenes": [{"type": "talking", "line": 0, "image": "s1.png"}]}}
    again = [{"op": "set_scenes", "scenes": [{"kind": "broll", "words": "b"}]}]
    assert assistant.apply(paid, again)[2] == []                                     # a picture is never thrown away


def test_the_note_reaches_the_prompts(client, user):
    pid = new_ad(client)["id"]
    sc = {**SCRIPT, "scenes": [{**SCRIPT["scenes"][0], "note": "the logo stays visible"}, SCRIPT["scenes"][1]]}
    P = client.put(f"/api/projects/{pid}/script", json=sc).json()
    assert P["script"]["scenes"][0]["note"] == "the logo stays visible"
    t = projects.load_timeline(pid)
    assert prompts.gather(t, t["scenes"][0]["id"])["note"] == "the logo stays visible"
    assert "note" in prompts._FREE                                        # it goes to the prompt writer


def test_the_ai_answer_is_read_and_checked(client, user, monkeypatch):
    pid = new_ad(client)["id"]
    client.put(f"/api/projects/{pid}/script", json=SCRIPT)
    monkeypatch.setattr(config, "MOCK_MODE", False)
    seen = {}

    def fake(system, text, images=None, max_tokens=4000, model=None, schema=None, on_text=None, reasoning=None):
        seen["text"], seen["schema"], seen["reasoning"], seen["model"] = text, schema, reasoning, model
        return json.dumps({"reply": "Scene 1 is now in a cafe.", "chips": ["Nice", "Change again"],
                           "changes": [{"op": "set_scenario", "scene": 1, "text": "In a cafe, he smiles"}],
                           "offer": {"action": "clip", "scene": 7}}), {"prompt_tokens": 10, "completion_tokens": 5}, "r"
    monkeypatch.setattr(llm, "chat", fake)
    r = ask(client, pid, "put scene 1 in a cafe").json()
    m = r["messages"][-1]
    assert m["text"] == "Scene 1 is now in a cafe." and m["chips"] == ["Nice", "Change again"]
    assert m["offer"] == {"action": "pictures"}         # no scene 7: no clip; no picture yet, so their button
    assert r["project"]["script"]["scenes"][0]["motion_prompt"] == "In a cafe, he smiles"
    state = json.loads(seen["text"].split("STATE OF THE AD:\n")[1].split("\n\nTHE CHAT")[0])
    assert state["scenes"][1] == {"n": 2, "kind": "broll", "words": "Baggy b 49 DT", "scenario": "close-up of the fabric",
                                  "note": "", "has_picture": False, "has_clip": False}   # only what the seller sees
    assert state["length_seconds"] is None
    assert "image_prompt" not in seen["text"]
    assert any(u["step"] == "assistant" for u in usage.for_ad(pid))
    assert seen["schema"] is assistant.ANSWER                                   # the answer fills a strict form
    assert seen["reasoning"] == config.ASSISTANT_REASONING == "low"                 # a short think: the first word in ~4 s
    assert seen["model"] == config.ASSISTANT_MODEL == "anthropic/claude-haiku-5.5"   # the chat's own model


def _strict(node, path="answer"):
    """What strict structured output asks of a form: every object closed, every property required."""
    if isinstance(node, dict):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"]), path
        for k, v in node.items():
            _strict(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _strict(v, f"{path}[{i}]")


def test_the_form_is_strict_and_matches_what_apply_reads():
    _strict(assistant.ANSWER)
    item = assistant.ANSWER["properties"]["changes"]["items"]
    assert item["properties"]["op"]["enum"] == assistant.OPS
    # a change as the form gives it (every field there, unused ones null) is applied like a short one
    flat = {k: None for k in item["properties"]}
    p = {"script": {**SCRIPT, "scenes": [dict(s) for s in SCRIPT["scenes"]]}}
    new, details, done = assistant.apply(p, [{**flat, "op": "set_length", "value": "30"},
                                             {**flat, "op": "set_note", "scene": 2, "text": "logo visible"}])
    assert details == {"length": 30} and done == ["length:30", "note:2"] and new["scenes"][1]["note"] == "logo visible"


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


def test_settings_show_the_chat_messages_today(client, user, monkeypatch):
    monkeypatch.setattr(config, "ASSISTANT_DAILY", 20)
    pid = new_ad(client)["id"]
    ask(client, pid, "hi")
    a = client.get("/api/account/usage").json()["assistant"]
    assert a["used"] == 1 and a["limit"] == 20 and a["resets_at"] > __import__("time").time()


def test_new_scenes_add_up_to_the_length_and_end_with_the_pictures_button(client, user, monkeypatch):
    """Seen with the real AI: scenes kept 3 s each (21 s for a 30 s ad), and 'make the pictures' came as a chip."""
    pid = new_ad(client)["id"]
    monkeypatch.setattr(config, "MOCK_MODE", False)
    words = "Chouf hedha el sac fi jlid asli w design mezyen barsha"            # 11 words: about 5 s to say
    scenes = [{"kind": "talking", "words": words, "scenario": "she shows the bag", "note": ""},
              {"kind": "broll", "words": "", "scenario": "the bag on a table", "note": ""},
              {"kind": "talking", "words": "Soumou 89 DT barka, commandi tawa!", "scenario": "she smiles", "note": ""}]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (json.dumps({
        "reply": "Done!", "chips": [], "offer": None,
        "changes": [{"op": "set_length", "value": "15"}, {"op": "set_scenes", "scenes": scenes}]}), {}, "r"))
    r = ask(client, pid, "15 seconds").json()
    secs = [s["duration"] for s in r["project"]["script"]["scenes"]]
    assert 13 <= sum(secs) <= 15 and all(2 <= s <= 6 for s in secs)
    assert secs[0] >= len(words.split()) / 2.5                                   # time to say its words
    assert r["messages"][-1]["offer"] == {"action": "pictures"}


def test_the_reply_streams_while_the_ai_writes_it(client, user):
    pid = new_ad(client)["id"]
    with client.stream("POST", f"/api/projects/{pid}/assistant/stream", json={"message": "hello", "lang": "en"}) as r:
        events = [json.loads(line) for line in r.iter_lines() if line]
    texts = [e["text"] for e in events if e["t"] == "text"]
    assert len(texts) > 2 and texts[-1] == "How long should your ad be?"            # word by word
    assert events[-1]["t"] == "done" and events[-1]["messages"][-1]["text"] == texts[-1]
    assert events[-1]["project"]["id"] == pid


def test_the_reply_is_read_out_of_an_answer_still_being_written():
    f = assistant.partial_reply
    assert f('{"re') == "" and f('{"reply": "Nice, a b') == "Nice, a b"
    assert f('{"reply":"caf\\u00e9 \\"ok\\"", "chips"') == 'café "ok"' and f('{"reply":"x\\u00') == "x"


def test_an_emoji_in_the_reply_never_breaks_the_stream():
    """Review #7: an emoji written as two escapes is read only when both are there (never half of it)."""
    f = assistant.partial_reply
    assert f('{"reply": "ok \\ud83d') == "ok " and f('{"reply": "ok \\ud83d\\ude0a yes"') == "ok 😊 yes"
    json.dumps({"t": "text", "text": f('{"reply": "ok \\ud83d\\ude0a')}).encode("utf-8")      # sendable


def test_the_stream_reads_the_pieces_of_the_answer(monkeypatch):
    import httpx
    from app.services import background
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    events = ['data: {"id": "g1", "choices": [{"delta": {"content": "{\\"reply\\": \\"Hi"}}]}', ": OPENROUTER PROCESSING",
              'data: {"id": "g1", "choices": [{"delta": {"content": " there\\"}"}}], "usage": {"cost": 0.01}}', "data: [DONE]"]
    sent = []
    monkeypatch.setattr(background, "http", lambda: httpx.AsyncClient(transport=httpx.MockTransport(
        lambda req: sent.append(json.loads(req.content)) or httpx.Response(200, text="\n\n".join(events)))))
    seen = []
    answer, use, rid = llm.chat("s", "t", on_text=seen.append)
    assert answer == '{"reply": "Hi there"}' and use == {"cost": 0.01} and rid == "g1"
    assert seen == ['{"reply": "Hi', answer] and sent[0]["stream"] is True
    llm.chat("s", "t", reasoning="low")
    llm.chat("s", "t", reasoning="off")
    assert sent[1]["reasoning"] == {"effort": "low"} and sent[2]["reasoning"] == {"enabled": False}


def test_the_size_caps_come_from_one_place_and_hold_everywhere(client, user, monkeypatch):
    """#72: each form field and what the free chat sends to its AI are capped by config; how much an ad says isn't."""
    pid = new_ad(client)["id"]
    long_ad = {"actor_prompt": "", "lines": [{"text": "kelma " * 80} for _ in range(10)],   # 800 words: they pay for it
               "scenes": [{"type": "talking", "line": j} for j in range(10)]}
    assert client.put(f"/api/projects/{pid}/script", json=long_ad).status_code == 200
    field = {"actor_prompt": "", "lines": [{"text": "x" * (config.MAX_WORDS_CHARS + 1)}],
             "scenes": [{"type": "talking", "line": 0}]}
    assert client.put(f"/api/projects/{pid}/script", json=field).status_code == 422
    note = {"actor_prompt": "", "lines": [{"text": "Chouf"}],
            "scenes": [{"type": "talking", "line": 0, "note": "n" * (config.MAX_NOTE_CHARS + 1)}]}
    assert client.put(f"/api/projects/{pid}/script", json=note).status_code == 422
    many = {"actor_prompt": "", "lines": [], "scenes": [{"type": "broll"}] * (config.MAX_SCENES + 1)}
    assert client.put(f"/api/projects/{pid}/script", json=many).status_code == 422
    assert ask(client, pid, "x" * (config.MAX_CHAT_CHARS + 1)).status_code == 422
    assert client.get("/api/config").json()["limits"]["note_chars"] == config.MAX_NOTE_CHARS
    # what the free chat sends: the history and the ad's scenes stay small however long they are
    chat = [{"role": "user" if j % 2 else "ai", "text": "w" * 1900} for j in range(12)]
    assert len(assistant._history(chat)) <= config.MAX_HISTORY_CHARS + 20
    big = {"scenes": [{"n": j, "kind": "talking", "words": "w" * 500, "scenario": "s" * 1000, "note": "n" * 500,
                       "has_picture": False, "has_clip": False} for j in range(config.MAX_SCENES)]}
    assert len(json.dumps(assistant._shorten(big), ensure_ascii=False)) <= config.MAX_STATE_CHARS * 1.1
    monkeypatch.setattr(config, "MOCK_MODE", False)
    seen = {}
    monkeypatch.setattr(llm, "chat", lambda system, text, *a, **k: (seen.update(text=text) or json.dumps(
        {"reply": "r" * 5000, "chips": [], "changes": [], "offer": None}), {}, "g"))
    assert len(ask(client, pid, "hi").json()["messages"][-1]["text"]) == config.MAX_REPLY_CHARS
    assert "kelma kelma" in seen["text"]                     # the ad itself is never shortened, only what the AI reads


def test_too_many_scenes_from_the_ai_is_refused_not_a_crash(client, user, monkeypatch):
    """Review #6: the AI adding a scene past the caps gets a polite refusal; the message is kept."""
    pid = new_ad(client)["id"]
    full = {"actor_prompt": "", "lines": [{"text": "Chouf"} for _ in range(config.MAX_SCENES)],
            "scenes": [{"type": "talking", "line": j} for j in range(config.MAX_SCENES)]}
    assert client.put(f"/api/projects/{pid}/script", json=full).status_code == 200
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (json.dumps({"reply": "Added.", "chips": [], "offer": None,
        "changes": [{"op": "add_scene", "after": 1, "kind": "talking", "words": "Zid", "scenario": "x", "note": ""}]}), {}, "g"))
    r = ask(client, pid, "add a scene")
    assert r.status_code == 200 and not r.json()["messages"][-1]["done"]          # nothing added past the cap
    assert len(r.json()["project"]["script"]["scenes"]) == config.MAX_SCENES
