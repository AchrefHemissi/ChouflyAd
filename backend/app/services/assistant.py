"""The assistant (#54, #55): the seller talks to the AI, which fills the ad for them.

It is phase 1 of the AI (#50). It learns the ad's idea (or the seller's own speech) and its length, then makes the
scenes and fills what the seller sees and can change on the screens: the kind of ad, the length, and each scene's
words, kind, scenario and note. It asks a question only when what the seller said isn't clear. It never writes
prompts: the backend does that (phase 2, prompts.english) from the filled forms when a picture or video is made,
following each scene's note for what the forms don't say.

Its changes land at once, with one step of Undo. Pictures and clips cost credits: the AI asks the seller, as a
button with its price, and the generation starts only when the seller taps it.

The chat is free, with a daily limit per account (config.ASSISTANT_DAILY). It is kept per ad in chat.json, next
to the ad's files.
"""
import json
import re
import time

from ..infrastructure import config
from ..repositories import projects as repo
from . import costs, llm, projects, scenario
from .errors import AppError

KEEP = 80            # messages kept per ad
HISTORY = 12         # messages the AI reads back
OFFERS = ("pictures", "picture", "clips", "clip")
LENGTHS = (15, 30, 60)
LANGUAGES = {"fr": "French", "en": "English", "ar": "Tunisian Arabic (Derja, in Arabic letters)"}


# ---------------------------------------------------------------- the chat, kept per ad
def _file(pid: str):
    return projects.pdir(pid) / "chat.json"


def load(pid: str) -> dict:
    f = _file(pid)
    try:
        data = json.loads(f.read_text()) if f.is_file() else {}
    except ValueError:
        data = {}
    return {"messages": data.get("messages") or [], "undo": data.get("undo")}


def _save(pid: str, data: dict) -> None:
    data["messages"] = data["messages"][-KEEP:]
    _file(pid).write_text(json.dumps(data, ensure_ascii=False))


def _midnight(days: int = 0) -> float:
    t = time.localtime()
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday + days, 0, 0, 0, 0, 0, -1))


def usage(owner_id: int) -> dict:
    """For Settings › Usage: the chat's messages today, the daily limit, and when the count starts again."""
    return {"used": used_today(owner_id), "limit": config.ASSISTANT_DAILY, "resets_at": _midnight(1)}


def used_today(owner_id: int) -> int:
    """The seller's messages since midnight (server time), over all their ads."""
    midnight = _midnight()
    return sum(1 for pid in repo.ids_for_owner(owner_id) for m in load(pid)["messages"]
               if m.get("role") == "user" and m.get("at", 0) >= midnight)


# ---------------------------------------------------------------- what the AI sees: only the visible fields
def _words_of(lines: list, s: dict) -> str:
    return lines[s["line"]]["text"] if s.get("line") is not None and s["line"] < len(lines) else ""


def _state(p: dict) -> dict:
    sc = p.get("script") or {"lines": [], "scenes": []}
    lines, scenes = sc.get("lines") or [], sc.get("scenes") or []
    return {
        "product_photos": len(p.get("photos") or []),
        "brand": p.get("brand") or "",
        "kind_of_ad": p.get("format") or "auto",
        "kinds_of_ad": {"auto": "none of these fits", **scenario.FORMATS},
        "length_seconds": p.get("length"),
        "actor_chosen": bool((p.get("actor") or {}).get("image")),
        "scenes": [{"n": j + 1, "kind": s["type"], "words": _words_of(lines, s),
                    "scenario": s.get("motion_prompt") or "", "note": s.get("note") or "",
                    "has_picture": bool(s.get("image")), "has_clip": bool(s.get("clip"))}
                   for j, s in enumerate(scenes)],
    }


SYSTEM = """You are the assistant inside chouflyAd, an app where Tunisian sellers make short vertical video ads
(9:16) for their products. The seller talks to you instead of filling forms: you make the ad's scenes and fill
them, and they check and change what you did. You do phase 1: after it, the app writes the prompts and makes the
pictures and clips from what you filled.

WHAT YOU FILL (only what the seller sees on the screen; nothing else exists for you):
- the kind of ad: one of the keys of "kinds_of_ad" in the state ("auto" if none fits); each says how that kind
  of ad goes: follow it when you make the scenes;
- the length: 15, 30 or 60 seconds;
- each scene:
  - "words": what is said out loud, in the seller's Derja (Latin letters, the way Tunisians write online, unless
    the seller writes in Arabic letters). TUNISIAN Derja only, never Moroccan or Algerian: barcha (not bzaf),
    hedha / hedhi (not had), tawa (not daba), chnowa (not chno / wach), 3andek, mta3ek, yesser, behi, 9adech;
  - "kind": "talking" (a person says the words to the camera) or "broll" (a shot of the product, a place or
    anything, with the voice over it, or silent);
  - "scenario": one or two short sentences in the language asked at the end: what we see and what happens;
  - "note": only for what the seller wants and the other fields can't say (e.g. "the logo stays visible", "the
    red version of the bag"); usually empty.
You NEVER write prompts, camera jargon, framing names or anything technical: the app does that.

PHASE 1, IN ORDER:
1. No product photo yet: ask for the product photos (the Product button). Nothing else.
2. Learn what you need: the idea of the ad (what it shows, for whom, the offer) OR the seller's own speech, and
   the length. Take what the seller already said (the state, the chat, the product photos); ask only what is
   missing or unclear, ONE short question at a time, with 2 to 5 answers to tap in "chips" (made for that question;
   add "You choose" when it fits). Never more than 3 questions before you make the scenes. If the seller says
   "you choose", decide yourself. NEVER invent a price: ask for it, or write [price]. Never promise what the seller
   didn't say (delivery, a discount, a gift, limited stock, a guarantee): a call to action without it is fine.
3. Make the scenes with "set_scenes": a hook first, what makes the product good, the price or offer, a call to
   action last. Their speech: keep their words exactly, cut into scenes. Fit the length: about 2.5 spoken words a
   second (15 s: about 30 words in all, 30 s: about 65, 60 s: about 130), a scene is 2 to 6 seconds (15 s: 3-5
   scenes, 30 s: 5-9, 60 s: 9-16); the app gives each scene its seconds. Mix talking and broll scenes when
   it fits the kind of ad. Every scene gets a scenario. Set the length and the kind of ad too.
4. Phase 1 ends: say in one sentence what you made, ask the seller to check the scenes, and ask if they want the
   pictures made: offer "pictures". Once every scene has its picture, offer "clips". Making pictures or clips is
   never a chip: the offer is its button.

AFTER THAT: change only what the seller asks; a request can touch any scene or several; if it is not clear which
scene, ask. Scenes are numbered from 1. "set_scenes" replaces every scene: use it only when there are no scenes,
or the seller wants to start again and no scene has a picture or clip yet.

PICTURES AND CLIPS cost credits: you only OFFER them, at most one per reply, and the app starts them when the seller
taps the button: "pictures" (every missing picture), "picture" (one scene: "scene"), "clips" (every missing clip,
for scenes that have their picture), "clip" (one scene). Never say they are being made.

Write "reply" and "chips" in the language asked at the end, whatever language the seller writes in (only the
scenes' words are in Derja), in 1 to 3 short, warm sentences; never repeat the scenes in your reply (the seller sees them). Tunisian context: Derja, local places,
prices in DT.

CHANGES (applied at once; the seller can undo them):
{"op": "set_kind_of_ad", "value": "try_on"}
{"op": "set_length", "value": "30"}
{"op": "set_scenes", "scenes": [{"kind": "talking", "words": "...", "scenario": "...", "note": ""}, ...]}
{"op": "set_words", "scene": 2, "text": "..."}
{"op": "set_scenario", "scene": 2, "text": "..."}
{"op": "set_note", "scene": 2, "text": "..."}
{"op": "set_kind", "scene": 2, "value": "talking" | "broll"}
{"op": "add_scene", "after": 0, "kind": "talking", "words": "...", "scenario": "...", "note": ""}   (after 0 = first)
{"op": "delete_scene", "scene": 3}

Return ONLY valid JSON, no markdown (in a change, a field it doesn't use is null):
{"reply": "...", "chips": ["..."], "changes": [...], "offer": null}"""


# The form the AI's answer must fill (structured output): the model can't return broken JSON, an unknown change or
# a length of 45. Flat changes (every field there, unused ones null) work with every model that fills forms.
# apply() still checks every value: the form is the first net, not the only one.
OPS = ["set_kind_of_ad", "set_length", "set_scenes", "set_words", "set_scenario", "set_note", "set_kind",
       "add_scene", "delete_scene"]
_TEXT, _INT = {"type": ["string", "null"]}, {"type": ["integer", "null"]}
_KIND = {"type": ["string", "null"], "enum": ["talking", "broll", None]}


def _obj(props: dict) -> dict:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


ANSWER = _obj({
    "reply": {"type": "string"},
    "chips": {"type": "array", "items": {"type": "string"}},
    "changes": {"type": "array", "items": _obj({
        "op": {"type": "string", "enum": OPS},
        "scene": _INT, "after": _INT, "value": _TEXT, "text": _TEXT,
        "kind": _KIND, "words": _TEXT, "scenario": _TEXT, "note": _TEXT,
        "scenes": {"anyOf": [{"type": "null"}, {"type": "array", "items": _obj({
            "kind": {"type": "string", "enum": ["talking", "broll"]},
            "words": {"type": "string"}, "scenario": {"type": "string"}, "note": {"type": "string"}})}]},
    })},
    "offer": {"anyOf": [{"type": "null"}, _obj({"action": {"type": "string", "enum": list(OFFERS)}, "scene": _INT})]},
})


def _shorten(state: dict) -> dict:
    """The ad's scenes as the AI reads them, within MAX_STATE_CHARS (#72): they are re-sent with every message of
    the free chat, so a long ad has its scenes' texts shortened for the AI (never in the ad itself)."""
    size = len(json.dumps(state, ensure_ascii=False))
    scenes = state["scenes"]
    if size <= config.MAX_STATE_CHARS or not scenes:
        return state
    others = size - sum(len(json.dumps(s, ensure_ascii=False)) for s in scenes)
    each = max(30, (config.MAX_STATE_CHARS - others) // len(scenes) // 3 - 40)   # 3 texts a scene, plus its keys
    for s in scenes:
        for k in ("words", "scenario", "note"):
            if len(s[k]) > each:
                s[k] = s[k][:each].rstrip() + "…"
    return state


def _history(messages: list[dict]) -> str:
    """The last messages the AI reads back, newest kept first, within MAX_HISTORY_CHARS (#72): a long chat doesn't
    cost more with every message."""
    out, size = [], 0
    for m in reversed(messages[-HISTORY:]):
        line = f"{'SELLER' if m['role'] == 'user' else 'YOU'}: {m.get('text', '')}"
        if out and size + len(line) > config.MAX_HISTORY_CHARS:
            break
        out.append(line[:config.MAX_HISTORY_CHARS])
        size += len(line)
    return "\n".join(reversed(out))


_REPLY = re.compile(r'"reply"\s*:\s*"')


def partial_reply(answer: str) -> str:
    """The reply out of an answer still being written ({"reply": "Nice, a bag...): what is there so far."""
    m = _REPLY.search(answer)
    if not m:
        return ""
    out, i = [], m.end()
    while i < len(answer):
        ch = answer[i]
        if ch == '"':
            break
        if ch == "\\":
            esc = answer[i:i + 6] if answer[i + 1:i + 2] == "u" else answer[i:i + 2]
            if len(esc) < (6 if esc[1:2] == "u" else 2):
                break                                   # half an escape: wait for the rest
            if esc[1:2] == "u" and "d800" <= esc[2:].lower() < "dc00":   # an emoji comes as two \u escapes: both
                esc = answer[i:i + 12]
                if len(esc) < 12:
                    break
            try:
                out.append(json.loads(f'"{esc}"'))
            except ValueError:
                pass
            i += len(esc)
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _think(p: dict, messages: list[dict], lang: str, on_reply=None) -> dict:
    """One AI call: the state and the last messages in, a reply with changes and an offer out. `on_reply` is
    called with the reply so far while the AI writes it (the chat shows it as it comes)."""
    if config.MOCK_MODE:
        got = _mock(p, messages[-1]["text"])
        if on_reply:
            words = got["reply"].split(" ")
            for k in range(1, len(words) + 1):
                on_reply(" ".join(words[:k]))
        return got
    talk = _history(messages)
    text = (f"STATE OF THE AD:\n{json.dumps(_shorten(_state(p)), ensure_ascii=False)}\n\nTHE CHAT SO FAR:\n{talk}\n\n"
            f"Write \"reply\", \"chips\" and the scenes' \"scenario\" and \"note\" in {LANGUAGES.get(lang, LANGUAGES['fr'])}, "
            "even if the seller writes in another language (the scenes' words stay in Derja).")
    photos = [projects.pdir(p["id"]) / ph for ph in (p.get("photos") or [])[:3]]
    seen = {"reply": ""}

    def on_text(answer: str) -> None:
        r = partial_reply(answer)
        if r != seen["reply"]:
            seen["reply"] = r
            on_reply(r)
    answer, usage, rid = llm.chat(SYSTEM, text, photos, max_tokens=4000, schema=ANSWER,
                                  model=config.ASSISTANT_MODEL, on_text=on_text if on_reply else None,
                                  reasoning=config.ASSISTANT_REASONING)
    costs.llm_call(p["id"], "assistant", usage, rid, model=config.ASSISTANT_MODEL)
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
    except ValueError:
        got = {}
    return got if isinstance(got, dict) and got.get("reply") else {"reply": answer.strip()[:600]}


MOCK_TEXT = "Chouf hedha! El produit elli kol chay fih mezyen. Soumou [price] DT barka. Commandi tawa!"


def _mock(p: dict, said: str) -> dict:
    """Test mode: a few fixed answers, enough to try every path without an AI."""
    scenes = (p.get("script") or {}).get("scenes") or []
    if not p.get("photos"):
        return {"reply": "Add your product photos first (the Product button), then tell me about your ad."}
    if not scenes:
        n = next((int(x) for x in re.findall(r"\b(15|30|60)\b", said)), None)
        if not n and not p.get("length"):
            return {"reply": "How long should your ad be?", "chips": ["15 s", "30 s", "60 s", "You choose"]}
        speech = said if len(said.split()) >= 12 else MOCK_TEXT
        parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+", speech) if x.strip()]
        new = [{"kind": "talking" if j % 2 == 0 else "broll", "words": w, "scenario": "the product on a table"}
               for j, w in enumerate(parts)]
        changes = ([{"op": "set_length", "value": n}] if n else []) + [{"op": "set_scenes", "scenes": new}]
        return {"reply": f"I made {len(new)} scenes. Check them; shall I make the pictures?",
                "changes": changes, "offer": {"action": "pictures"}}
    return {"reply": "Done: scene 1 changed.",
            "changes": [{"op": "set_scenario", "scene": 1, "text": said}],
            "offer": {"action": "picture", "scene": 1}}


# ---------------------------------------------------------------- applying the changes
def _cards(script: dict) -> list[dict]:
    lines = script.get("lines") or []
    return [{"s": dict(s), "text": lines[s["line"]]["text"] if s.get("line") is not None and s["line"] < len(lines) else ""}
            for s in script.get("scenes") or []]


def _from_cards(script: dict, cards: list[dict]) -> dict:
    """The scenes in order, each with its words: the lines are written again in that order (the frontend's
    fromCards). Lines are matched by their words when saved, so recordings stay with their words."""
    lines, scenes = [], []
    for c in cards:
        s = dict(c["s"])
        if s["type"] == "talking" or c["text"].strip():
            lines.append({"text": c["text"].strip()})
            s["line"] = len(lines) - 1
        else:
            s["line"] = None
        scenes.append(s)
    sheet = script.get("sheet") or {}
    return {"actor_prompt": script.get("actor_prompt") or "", "story": script.get("story"),
            "sheet": {k: sheet.get(k) or "" for k in ("wardrobe", "place", "light", "ambience")},
            "lines": lines, "scenes": scenes}


def _blank(kind: str) -> dict:
    return {"type": kind, "line": None, "image_prompt": "", "motion_prompt": "", "overlay": "", "duration": 3,
            "meaning": "", "emotion": "", "shot": "", "cue": "", "camera": "", "setting": "", "subtitles": True, "note": ""}


def _clean(v, n: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _new_card(c: dict) -> dict | None:
    """A scene the AI made -> a card, or None if it doesn't fit (a talking scene says something)."""
    kind, words = c.get("kind"), _clean(c.get("words"), config.MAX_WORDS_CHARS)
    if kind not in ("talking", "broll") or (kind == "talking" and not words):
        return None
    s = _blank(kind)
    s["motion_prompt"] = _clean(c.get("scenario"), config.MAX_SCENARIO_CHARS)
    s["note"] = _clean(c.get("note"), config.MAX_NOTE_CHARS)
    return {"s": s, "text": words}


def apply(p: dict, changes: list) -> tuple[dict | None, dict, list[str]]:
    """The AI's changes on the ad -> (new script or None, the ad's settings that change, what was done). A change
    that doesn't fit (a scene that doesn't exist, an unknown kind) is skipped, never guessed."""
    script = p.get("script") or {"lines": [], "scenes": []}
    cards = _cards(script)
    details, done, touched = {}, [], False
    for c in changes if isinstance(changes, list) else []:
        if not isinstance(c, dict):
            continue
        op = c.get("op")
        try:
            n = int(c.get("scene") or 0)
        except (TypeError, ValueError):
            n = 0
        ok = 1 <= n <= len(cards)
        text = _clean(c.get("text"), config.MAX_SCENARIO_CHARS)
        if op == "set_kind_of_ad" and c.get("value") in ("auto", *scenario.FORMATS):
            details["format"] = c["value"]
            done.append(f"kind:{c['value']}")
            continue
        length = int(c["value"]) if str(c.get("value") or "").strip().isdigit() else None   # "30" or 30
        if op == "set_length" and length in LENGTHS:
            details["length"] = length
            done.append(f"length:{length}")
            continue
        if op == "set_scenes" and isinstance(c.get("scenes"), list) \
                and not any(x["s"].get("image") or x["s"].get("clip") for x in cards):   # nothing paid is lost
            new = [x for x in (_new_card(x) for x in c["scenes"][:config.MAX_SCENES] if isinstance(x, dict)) if x]
            if not new:
                continue
            cards = new
            done.append(f"scenes:{len(new)}")
        elif op == "set_words" and ok and text:
            cards[n - 1]["text"] = text[:config.MAX_WORDS_CHARS]
            done.append(f"words:{n}")
        elif op == "set_scenario" and ok:
            cards[n - 1]["s"]["motion_prompt"] = text
            done.append(f"scenario:{n}")
        elif op == "set_note" and ok:
            cards[n - 1]["s"]["note"] = text[:config.MAX_NOTE_CHARS]
            done.append(f"note:{n}")
        elif op == "set_kind" and ok and c.get("value") in ("talking", "broll"):
            s = cards[n - 1]["s"]
            if s["type"] == c["value"]:
                continue
            s.update(type=c["value"], image_prompt="", shot="")       # a new kind of shot: its picture changes
            done.append(f"kind:{n}")
        elif op == "add_scene" and len(cards) < config.MAX_SCENES and (card := _new_card(c)):
            try:
                at = max(0, min(int(c.get("after") or 0), len(cards)))
            except (TypeError, ValueError):
                at = len(cards)
            cards.insert(at, card)
            done.append(f"add:{at + 1}")
        elif op == "delete_scene" and ok and len(cards) > 1:          # an ad keeps at least one scene
            cards.pop(n - 1)
            done.append(f"delete:{n}")
        else:
            continue
        touched = True
    if any(d.startswith("scenes:") for d in done):
        _fit(cards, details.get("length") or p.get("length"))
    return (_from_cards(script, cards) if touched else None), details, done


def _fit(cards: list[dict], length) -> None:
    """New scenes get their seconds: enough to say the words (2.5 a second), 2 to 6 s, adding up to the ad's length."""
    need = [max(2.0, len(c["text"].split()) / 2.5 + 0.5) if c["text"] else 3.0 for c in cards]
    k = (length / sum(need)) if length in LENGTHS else 1
    for c, n in zip(cards, need):
        c["s"]["duration"] = max(2.0, min(6.0, round(max(n * k, n if c["text"] else 0) * 2) / 2))


def _offer(o, n_scenes: int) -> dict | None:
    if not isinstance(o, dict) or o.get("action") not in OFFERS or not n_scenes:
        return None
    a = o["action"]
    if a in ("picture", "clip"):
        try:
            n = int(o.get("scene") or 0)
        except (TypeError, ValueError):
            return None
        return {"action": a, "scene": n} if 1 <= n <= n_scenes else None
    return {"action": a}


# ---------------------------------------------------------------- the two things the seller does
def check(pid: str, owner_id: int) -> dict:
    """Refused before the AI is asked: the day's messages are used up, or the ad is being made."""
    if used_today(owner_id) >= config.ASSISTANT_DAILY:
        raise AppError("assistant_limit", n=config.ASSISTANT_DAILY)
    p = projects.load(pid)
    if projects.is_busy(p):
        raise AppError("ad_busy")
    return p


def ask(pid: str, owner_id: int, message: str, lang: str, save_script, save_details, on_reply=None) -> dict:
    """The seller's message -> the AI's answer, its changes applied at once (one step of Undo)."""
    p = check(pid, owner_id)
    data = load(pid)
    data["messages"].append({"role": "user", "text": message.strip()[:config.MAX_CHAT_CHARS], "at": time.time()})
    got = _think(p, data["messages"], lang, on_reply)
    new, details, done = apply(p, got.get("changes"))
    before = {"script": p.get("script"), "format": p.get("format") or "auto", "length": p.get("length")} if done else None
    refused, saved = "", False
    try:
        if new is not None:
            save_script(new)
            saved = True
        if details:
            save_details(details)
    except AppError as e:              # the changes don't make a valid ad: nothing is changed, the seller is told
        if saved:                      # the scenes were saved but the settings weren't: put the scenes back
            old = p.get("script") or {}
            try:
                save_script(_from_cards(old, _cards(old)))
            except AppError:
                pass
        new, done, before, refused = None, [], None, e.code
    n = len((new or projects.load(pid).get("script") or {}).get("scenes") or [])
    chips = [_clean(c, 60) for c in (got.get("chips") or []) if str(c).strip()][:5]
    offer = _offer(got.get("offer"), n)
    scenes = (new or p.get("script") or {}).get("scenes") or []
    if not offer and done and scenes and not any(s.get("image") for s in scenes):   # until there are pictures,
        offer = {"action": "pictures"}                                              # a change ends with their button
    data["messages"].append({"role": "ai", "text": str(got.get("reply") or "").strip()[:config.MAX_REPLY_CHARS], "chips": chips,
                             "offer": offer, "done": done, "refused": refused, "at": time.time()})
    data["undo"] = before if done else data.get("undo")
    _save(pid, data)
    return data


def undo(pid: str, save_script, save_details) -> dict:
    """Puts back the ad as it was before the AI's last changes."""
    data = load(pid)
    before = data.get("undo")
    if not before:
        raise AppError("nothing_to_undo")
    if projects.is_busy(projects.load(pid)):
        raise AppError("ad_busy")
    save_script(_from_cards(before.get("script") or {}, _cards(before.get("script") or {})))   # none: no scenes again
    save_details({"format": before.get("format") or "auto", "length": before.get("length")})
    for m in reversed(data["messages"]):
        if m.get("role") == "ai" and m.get("done"):
            m["undone"] = True
            break
    data["undo"] = None
    _save(pid, data)
    return data
