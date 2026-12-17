"""The assistant (#54): the seller talks, the AI learns the idea or speech and the length, makes the scenes and fills
only the visible fields; changes land at once with an Undo, pictures and clips are an offer to tap, and the chat is
free with a daily limit."""
import json

from app.infrastructure import config
from app.repositories import usage
from app.services import actors, assistant, credits, llm, places, projects, prompts
from tests.test_projects import new_ad, png

SCRIPT = {"actor_prompt": "", "lines": [{"text": "Chouf hedha"}, {"text": "Baggy b 49 DT"}],
          "scenes": [{"type": "talking", "line": 0, "motion_prompt": "he smiles"},
                     {"type": "broll", "line": 1, "motion_prompt": "close-up of the fabric"}]}


def ask(client, pid, message):
    return client.post(f"/api/projects/{pid}/assistant", json={"message": message, "lang": "en"})


def ready_ad(client) -> str:
    """An ad whose two cards are complete (#80): Copilot goes straight to the scenes."""
    pid = new_ad(client)["id"]
    assert client.put(f"/api/projects/{pid}", json={"info": "a baggy jean", "format": "review", "length": 30,
                                                       "speech_lang": "derja"}).status_code == 200
    return pid


def test_the_steps_cards_first_then_every_scene_and_undo_puts_back_one_step(client, user):
    """#80: no photo, it asks for them; then the cards' fields one at a time, in order; then the scenes."""
    bare = client.post("/api/projects", json={}).json()["id"]
    r = ask(client, bare, "hello")
    assert r.status_code == 200 and "product photos" in r.json()["messages"][-1]["text"]
    pid = new_ad(client)["id"]
    m = ask(client, pid, "hello").json()["messages"][-1]
    assert not m["done"] and "What do you sell" in m["text"]                        # what the ad is for, first
    m = ask(client, pid, "a baggy jean for students").json()["messages"][-1]
    assert m["done"] == ["about"] and "kind of ad" in m["text"]                     # no saved brand: not asked
    m = ask(client, pid, "a review").json()["messages"][-1]
    assert m["done"] == ["kind:review"] and "30 s" in m["chips"]
    speech = "Chouf hedha el baggy. Qmach mezyen w confort. Soumou 49 DT barka. Commandi tawa w ma tfawethech!"
    r = ask(client, pid, f"30 seconds please. {speech}").json()
    assert r["messages"][-1]["done"] == ["length:30"] and not r["project"]["script"]   # the cards first, then scenes
    m = ask(client, pid, "in derja").json()["messages"][-1]
    assert m["done"] == ["speech:derja"]                                             # the language the ad is spoken in
    r = ask(client, pid, speech).json()
    m, P = r["messages"][-1], r["project"]
    assert m["done"] == ["scenes:4"] and P["info"] == "a baggy jean for students" and P["format"] == "review"
    assert [l["text"] for l in P["script"]["lines"]] == speech.replace("! ", "!|").replace(". ", ".|").split("|")
    assert m["offer"]["action"] == "new_actor"           # no saved actor: a new one before the pictures, never made
    r = client.post(f"/api/projects/{pid}/assistant/undo").json()
    assert not r["project"]["script"]["scenes"] and r["project"]["length"] == 30       # back one step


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
                                  "note": "", "actor": None, "place": None,
                                  "has_picture": False, "has_clip": False}   # only what the seller sees
    assert state["video_settings"]["length_seconds"] is None and state["stage"] == "review"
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
    pid = ready_ad(client)
    monkeypatch.setattr(config, "MOCK_MODE", False)
    words = "Chouf hedha el sac fi jlid asli w design mezyen barsha"            # 11 words: about 5 s to say
    scenes = [{"kind": "talking", "words": words, "scenario": "she shows the bag", "note": ""},
              {"kind": "broll", "words": "", "scenario": "the bag on a table", "note": ""},
              {"kind": "talking", "words": "Soumou 89 DT barka, commandi tawa!", "scenario": "she smiles", "note": ""}]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (json.dumps({
        "reply": "Done!", "chips": [], "offer": None,
        "changes": [{"op": "set_length", "value": "15"}, {"op": "set_scenes", "value": "seller", "scenes": scenes}]}), {}, "r"))
    r = ask(client, pid, "15 seconds").json()
    secs = [s["duration"] for s in r["project"]["script"]["scenes"]]
    assert 13 <= sum(secs) <= 15 and all(2 <= s <= 6 for s in secs)
    assert secs[0] >= len(words.split()) / 2.5                                   # time to say its words
    assert r["messages"][-1]["offer"] == {"action": "new_actor", "description": ""}   # its button, never a chip


def test_the_reply_streams_while_the_ai_writes_it(client, user):
    pid = new_ad(client)["id"]
    with client.stream("POST", f"/api/projects/{pid}/assistant/stream", json={"message": "hello", "lang": "en"}) as r:
        events = [json.loads(line) for line in r.iter_lines() if line]
    texts = [e["text"] for e in events if e["t"] == "text"]
    assert len(texts) > 2 and texts[-1] == "What do you sell, and how do people use it?"   # word by word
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


def _saved(pid: str, owner: int, kind: str, words: str) -> int:
    """One of the seller's saved actors or places, as if made in an earlier ad."""
    rel = f"images/lib_{kind}_{words.split()[0]}.png"
    (projects.pdir(pid) / rel).write_bytes(png())
    return (actors.keep(pid, rel, owner, words) if kind == "actor" else places.keep(pid, rel, owner, words))["id"]


def _fake(monkeypatch, answer: dict) -> None:
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (json.dumps({"chips": [], "offer": None, **answer}), {}, "r"))


def test_one_message_fills_the_cards_and_the_scenes_wait_for_the_actors_and_places_question(client, user, monkeypatch):
    """#80: the cards' fields the seller gave land at once; scenes are refused until the seller says which actors
    and places; the question comes with their saved ones to pick, and Undo puts the cards back."""
    pid = new_ad(client)["id"]
    actor = _saved(pid, user["id"], "actor", "Photorealistic woman, 30, curly hair")
    place = _saved(pid, user["id"], "place", "a small perfume shop in Sousse")
    scene = {"kind": "talking", "words": "Chouf hedha el parfum", "scenario": "she smells it", "note": "",
             "actor": str(actor), "place": str(place)}
    _fake(monkeypatch, {"reply": "Lovely! Your actors or new ones?", "changes": [
        {"op": "set_about", "text": "a perfume in a glass bottle"}, {"op": "set_kind_of_ad", "value": "review"},
        {"op": "set_length", "value": "30"}, {"op": "set_speech_language", "value": "french"},
        {"op": "set_quality", "value": "hd"},
        {"op": "set_scenes", "scenes": [scene]}]})
    r = ask(client, pid, "a perfume, a review, 30 s").json()
    m, P = r["messages"][-1], r["project"]
    assert m["done"] == ["about", "kind:review", "length:30", "speech:french", "quality:standard"]   # no pack: Standard
    assert not P["script"] and P["info"] == "a perfume in a glass bottle"          # no scenes before the question
    assert [a["id"] for a in m["pick"]["actors"]] == [actor] and m["pick"]["places"][0]["id"] == place
    assert m["chips"] == [] and m["pick"]["actors"][0]["image"] == f"/api/actors/{actor}/image"
    r = client.post(f"/api/projects/{pid}/assistant/undo").json()
    assert r["project"]["info"] == "" and r["project"]["format"] == "auto"           # the cards back as they were


def test_the_seller_picks_saved_actors_and_places_and_every_scene_gets_them(client, user):
    pid = new_ad(client)["id"]
    actor = _saved(pid, user["id"], "actor", "Photorealistic man, 25, short beard")
    place = _saved(pid, user["id"], "place", "a street in Tunis")
    assert client.put(f"/api/projects/{pid}", json={"info": "a hoodie", "format": "try_on", "length": 15,
                                                       "speech_lang": "derja"}).status_code == 200
    m = ask(client, pid, "go").json()["messages"][-1]
    assert "pick" in m                                                    # cards chosen by hand: straight to the question
    before = credits.status(user["id"])["balance"]
    speech = "Chouf hedha el hoodie. Qmach mezyen w skhoun. Soumou 59 DT. Commandi tawa!"
    r = client.post(f"/api/projects/{pid}/assistant", json={"message": f"Use them. {speech}", "lang": "en",
                                                              "cast": {"actors": [actor], "places": [place]}}).json()
    m, P = r["messages"][-1], r["project"]
    assert m["done"] == ["scenes:5"] and "pick" not in m
    assert P["actor"]["from_actor"] == actor                                 # the talking scenes: their actor
    assert [pl["from_place"] for pl in P["places"]] == [place]               # every scene: their place
    assert m["offer"] == {"action": "pictures"}                              # nothing new to make first
    assert credits.status(user["id"])["balance"] == before                   # saved ones are free
    bad = client.post(f"/api/projects/{pid}/assistant", json={"message": "x", "cast": {"actors": "everyone"}})
    assert bad.status_code == 422


def test_a_saved_actor_the_seller_may_not_use_is_never_put_on_a_scene(client, user, second_user, monkeypatch):
    other = second_user()
    theirs = new_ad(other)["id"]
    stranger = _saved(theirs, other.get("/api/auth/me").json()["id"], "actor", "Photorealistic woman, 40")
    pid = ready_ad(client)
    assert client.put(f"/api/projects/{pid}/script", json=SCRIPT).status_code == 200
    _fake(monkeypatch, {"reply": "Done.", "changes": [{"op": "set_actor", "scene": 1, "value": str(stranger)}]})
    m = ask(client, pid, "use her in scene 1").json()["messages"][-1]
    assert m["done"] == [] and not projects.load(pid)["actor"].get("from_actor")


def test_words_copilot_wrote_wait_for_the_sellers_yes_before_anything_paid(client, user):
    """The seller's own words go straight on; words Copilot wrote are approved first, then the paid buttons come."""
    pid = ready_ad(client)
    m = ask(client, pid, "you write it").json()["messages"][-1]
    assert m["done"][0].startswith("scenes:") and m["offer"] is None                  # no button before the yes
    assert assistant.load(pid)["approve"]
    m = ask(client, pid, "ok").json()["messages"][-1]
    assert m["done"] == ["approved"] and m["offer"]["action"] == "new_actor"          # approved: the next paid step
    assert not assistant.load(pid)["approve"]


def test_the_forms_are_in_the_apps_language_and_the_reply_in_the_sellers(client, user, monkeypatch):
    """The form fields are in the app's language, never Derja (Arabic: Modern Standard); the reply talks like the
    seller; the scenes' words are in the language the ad is spoken in."""
    pid = ready_ad(client)
    seen = {}

    def fake(system, text, *a, **k):
        seen.update(system=system, text=text)
        return json.dumps({"reply": "Behi!", "chips": [], "changes": [], "offer": None}), {}, "r"
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(llm, "chat", fake)
    client.post(f"/api/projects/{pid}/assistant", json={"message": "a3tini fikra", "lang": "ar"})
    assert "The app's language: Modern Standard Arabic" in seen["text"] and "never Derja" in seen["text"]
    assert "spoken language: Tunisian Derja" in seen["text"]
    assert "ALWAYS in the app's" in seen["system"] and "style of their last message" in seen["system"]
    assert "Derja" not in assistant.LANGUAGES["ar"]


def test_a_pressed_offer_is_remembered_so_it_is_not_paid_twice(client, user):
    """#86: the button under Copilot's message goes once what it offered has started, also after a reload."""
    pid = ready_ad(client)
    data = assistant.load(pid)
    data["messages"].append({"role": "ai", "text": "Ok", "offer": {"action": "clip", "scene": 2}})
    assistant._save(pid, data)
    assistant.offer_used(pid, "clip", 1)                                              # another scene's video
    assistant.offer_used(pid, "pictures")
    assert "used" not in assistant.load(pid)["messages"][-1]
    assistant.offer_used(pid, "clip", 2)
    assert client.get(f"/api/projects/{pid}/assistant").json()["messages"][-1]["used"] is True


def test_starting_the_pictures_uses_up_the_chats_offer_and_a_refusal_does_not(client, user):
    """#86: through the app's own button: refused (no photo, no scenes) leaves the offer, started takes it."""
    pid = ready_ad(client)
    data = assistant.load(pid)
    data["messages"].append({"role": "ai", "text": "Ok", "offer": {"action": "pictures"}})
    assistant._save(pid, data)
    assert client.post(f"/api/projects/{pid}/images/all").status_code >= 400          # no scenes yet
    assert "used" not in assistant.load(pid)["messages"][-1]
    ask(client, pid, "you write it"); ask(client, pid, "ok")                           # the scenes, approved
    data = assistant.load(pid)
    data["messages"].append({"role": "ai", "text": "Ok", "offer": {"action": "pictures"}})
    assistant._save(pid, data)
    assert client.post(f"/api/projects/{pid}/images/all").status_code == 202
    assert assistant.load(pid)["messages"][-1]["used"] is True
