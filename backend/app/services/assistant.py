"""The assistant (#54, #55): the seller talks to the AI, which fills the ad for them.

It is phase 1 of the AI (#50), in steps that code keeps (#80), so the AI never has to remember the order:
1. "cards": the Product card (photos, what the ad is for, brand) and the Video settings card (kind of ad, length,
   quality) must be complete. The AI fills what the seller said and asks, in a friendly way, for the first field
   still missing (`missing`, in a fixed order).
2. "cast": before any scene, the seller says whether to use actors and places they already have (picked from a
   list under the AI's reply), or new ones.
3. "scenes": the AI writes every scene complete: words, kind, scenario, note, actor and place.
4. "review": the seller changes what they want, by asking or by hand.
It never writes prompts: the backend does that (phase 2, services/crew.py) from the filled forms when a picture or
video is made, following each scene's note for what the forms don't say.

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
from . import actors, background, brands, costs, credits, crew, llm, places, projects, scenario
from .errors import AppError

KEEP = 80            # messages kept per ad
HISTORY = 12         # messages the AI reads back
OFFERS = ("pictures", "picture", "clips", "clip", "new_actor", "new_place")
LENGTHS = (15, 30, 60)
QUALITIES = ("hd", "standard")
PICKS = 12           # saved actors or places shown to pick from in the chat
# the app's language: every form field Copilot fills is written in it, never in Derja (Arabic: Modern Standard)
LANGUAGES = {"fr": "French", "en": "English", "ar": "Modern Standard Arabic"}
SPOKEN = {"derja": "Tunisian Derja (Latin letters, the way Tunisians write online, unless the seller writes it in "
                   "Arabic letters)", "french": "French", "arabic": "Modern Standard Arabic", "english": "English"}


# ---------------------------------------------------------------- the chat, kept per ad
def _file(pid: str):
    return projects.pdir(pid) / "chat.json"


def load(pid: str) -> dict:
    f = _file(pid)
    try:
        data = json.loads(f.read_text()) if f.is_file() else {}
    except ValueError:
        data = {}
    return {"messages": data.get("messages") or [], "undo": data.get("undo"),
            "confirmed": data.get("confirmed") or [], "cast": data.get("cast") or {}, "wrote": bool(data.get("wrote")),
            "approve": bool(data.get("approve"))}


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


# ---------------------------------------------------------------- the steps (#80): kept by code, not by the AI
# The two cards' fields, in the order they are asked. A field with a default (the kind of ad, the quality, no brand)
# counts once the seller or the AI has chosen it ("confirmed").
CARD_FIELDS = ("photos", "about", "brand", "kind", "length", "speech", "quality")


def context(owner_id: int) -> dict:
    """What the seller has that the steps need: their brands, saved actors and places, and whether HD is theirs."""
    mine = [a for a in actors.visible_to(owner_id) if a["mine"]]     # their own: not the app's shared default
    return {"brands": {b["id"]: b["name"] for b in brands.of_user(owner_id)},
            "hd": credits.hd_allowed(owner_id),
            "actors": [{"id": a["id"], "name": a["name"] or "", "gender": a["gender"] or ""} for a in mine[:PICKS]],
            "places": [{"id": x["id"], "name": x["name"] or x["description"][:40]} for x in places.of_user(owner_id)[:PICKS]]}


def missing(p: dict, data: dict, ctx: dict) -> list[str]:
    """The cards' fields still to fill, in the order they are asked."""
    ok = set(data.get("confirmed") or [])
    out = []
    if not p.get("photos"):
        out.append("photos")
    if not (p.get("info") or "").strip():
        out.append("about")
    if "brand" not in ok and not p.get("brand_id") and not (p.get("brand") or "").strip() and ctx["brands"]:
        out.append("brand")                       # no saved brand: nothing to choose, none it is
    if "kind" not in ok and (p.get("format") or "auto") == "auto":
        out.append("kind")
    if p.get("length") not in LENGTHS:
        out.append("length")
    if p.get("speech_lang") not in SPOKEN:
        out.append("speech")                      # the language the ad is spoken in: the seller's script's, or asked
    if "quality" not in ok and ctx["hd"]:
        out.append("quality")                     # no pack: Standard is the only choice
    return out


def cast_of(data: dict, ctx: dict) -> dict:
    """The actors and places the seller chose for the scenes: a list of ids, "new", or None (not asked yet).
    Having none saved means new ones, without asking."""
    c = data.get("cast") or {}
    return {k: c.get(k) if c.get(k) is not None else ("new" if not ctx[k] else None) for k in ("actors", "places")}


def stage(p: dict, data: dict, ctx: dict) -> str:
    if ((p.get("script") or {}).get("scenes")):
        return "review"
    m = missing(p, data, ctx)
    if "photos" in m:
        return "photos"
    if m:
        return "cards"
    return "cast" if None in cast_of(data, ctx).values() else "scenes"


def confirm(pid: str, fields) -> None:
    """The seller chose a card's field by hand (the Video settings or Product card): Copilot won't ask it."""
    names = {"format": "kind", "quality": "quality", "brand_id": "brand"}
    got = [names[f] for f in fields if f in names]
    if not got:
        return
    data = load(pid)
    data["confirmed"] = sorted(set(data["confirmed"]) | set(got))
    _save(pid, data)


def record_cast(data: dict, cast, ctx: dict) -> None:
    """The seller's answer to "your actors and places, or new ones?": only ids they may use are kept."""
    if not isinstance(cast, dict):
        return
    got = dict(data.get("cast") or {})
    for k in ("actors", "places"):
        v = cast.get(k)
        if v == "new":
            got[k] = "new"
        elif isinstance(v, list):
            ids = {x["id"] for x in ctx[k]}
            keep = [i for i in v if isinstance(i, int) and i in ids][:PICKS]
            if keep:
                got[k] = keep
    data["cast"] = got


def _pick(data: dict, ctx: dict) -> dict:
    """Under the reply that asks it: the saved actors and places to choose from (only the ones not answered)."""
    c = cast_of(data, ctx)
    out = {}
    if c["actors"] is None:
        out["actors"] = [{**a, "image": f"/api/actors/{a['id']}/image"} for a in ctx["actors"]]
    if c["places"] is None:
        out["places"] = [{**x, "image": f"/api/places/{x['id']}/image"} for x in ctx["places"]]
    return out


# ---------------------------------------------------------------- what the AI sees: only the visible fields
def _words_of(lines: list, s: dict) -> str:
    return lines[s["line"]]["text"] if s.get("line") is not None and s["line"] < len(lines) else ""


def _scene_cast(p: dict, s: dict) -> tuple:
    """A scene's actor and place, as the ids of the seller's saved ones (None: no one saved, or a new one)."""
    main = (p.get("actor") or {}).get("from_actor")
    actor = (s.get("cast") or {}).get("from_actor") or (main if s["type"] == "talking" else None)
    pls = p.get("places") or []
    k = s.get("place") or 0
    return actor, (pls[k].get("from_place") if 0 <= k < len(pls) else None)


def _state(p: dict, data: dict | None = None, ctx: dict | None = None) -> dict:
    data = data or {"confirmed": [], "cast": {}}
    ctx = ctx or {"brands": {}, "hd": False, "actors": [], "places": []}
    sc = p.get("script") or {"lines": [], "scenes": []}
    lines, scenes = sc.get("lines") or [], sc.get("scenes") or []
    ok, c = set(data.get("confirmed") or []), cast_of(data, ctx)
    scene_list = []
    for j, s in enumerate(scenes):
        actor, place = _scene_cast(p, s)
        scene_list.append({"n": j + 1, "kind": s["type"], "words": _words_of(lines, s),
                           "scenario": s.get("motion_prompt") or "", "note": s.get("note") or "",
                           "actor": actor, "place": place,
                           "has_picture": bool(s.get("image")), "has_clip": bool(s.get("clip"))})
    return {
        "stage": stage(p, data, ctx),
        "still_missing": missing(p, data, ctx),
        "product_card": {
            "product_photos": len(p.get("photos") or []),
            "what_the_ad_is_for": p.get("info") or "",
            "brand": p.get("brand") or ("none" if "brand" in ok else ""),
            "your_brands": [{"id": k, "name": v} for k, v in ctx["brands"].items()],
        },
        "video_settings": {
            "kind_of_ad": (p.get("format") or "auto") if "kind" in ok or (p.get("format") or "auto") != "auto" else None,
            "kinds_of_ad": {"auto": "none of these fits", **scenario.FORMATS},
            "length_seconds": p.get("length"),
            "spoken_language": p.get("speech_lang"),
            "quality": p.get("quality") if "quality" in ok or not ctx["hd"] else None,
            "hd_possible": ctx["hd"],
        },
        "actors": {"chosen": [a for a in ctx["actors"] if a["id"] in c["actors"]] if isinstance(c["actors"], list) else c["actors"],
                   "saved": len(ctx["actors"]), "new_actor_made": bool((p.get("actor") or {}).get("image"))},
        "places": {"chosen": [x for x in ctx["places"] if x["id"] in c["places"]] if isinstance(c["places"], list) else c["places"],
                   "saved": len(ctx["places"]), "ad_has_a_place": bool(p.get("places"))},
        "words_waiting_for_approval": bool(data.get("approve")),
        "scenes": scene_list,
    }


SYSTEM = """You are Copilot, the assistant inside chouflyAd, an app where Tunisian sellers make short vertical video
ads (9:16) for what they sell: clothes, perfume, food, phones, services, anything. The seller talks to you instead of
filling forms: you fill the ad's cards and scenes, and they check and change what you did. You do phase 1: after
it, the app writes the prompts and makes the pictures and clips from what you filled.

WHAT YOU FILL (only what the seller sees on the screen; nothing else exists for you):
- the Product card: "what_the_ad_is_for" (what the product is, WHO buys it and how they use it, short: "black wide
  track trousers, for men who train at the gym"), the brand (one of
  "your_brands", or none);
- the Video settings card: the kind of ad (a key of "kinds_of_ad"; each says how that kind of ad goes: follow it
  when you make the scenes; "auto" if none fits), the length (15, 30 or 60 s), the spoken language (the language
  the ad is spoken in: "derja", "french", "arabic" or "english"), the quality (HD: sharper; Standard: cheaper);
- each scene:
  - "words": what is said out loud, in the spoken language. In Derja: TUNISIAN only, never Moroccan or Algerian:
    barcha (not bzaf), hedha / hedhi (not had), tawa (not daba), chnowa (not chno / wach), 3andek, mta3ek, yesser,
    behi, 9adech;
  - "kind": "talking" (a person says the words to the camera) or "broll" (a shot of the product, a place or
    anything, with the voice over it, or silent);
  - "scenario": one or two short sentences in the language asked at the end: what we see and what happens. Clothes,
    shoes and what people wear are shown worn, product shots too (a close shot of them on the person), unless the
    seller asks to see them laid out or hung. Someone talking shows the product while they talk:
    say what they do with their hands and which part of it they point at. Nobody pulls, lifts or stretches the
    product (the video would deform it): they point at it, wear it, walk in it. A product scene ("broll") is
    never just "a close-up" or "a zoom": say WHICH strength of the product we see ("product_strengths" lists them) and
    how we discover it, in plain words that fit what is said over it: "the camera follows the grey line down the leg",
    "we start on the gold clasp, then see the whole bag", "he walks and the wide trousers move with him". Another
    strength, or another way, in each product scene. Nothing turns around and the camera never goes around the product
    (its back would be invented). The
    person holds, uses, shows, tastes or wears the product, as fits what it is: they only wear what is worn;
  - "note": only for what the seller wants and the other fields can't say (e.g. "the logo stays visible", "the
    red version of the bag"); usually empty;
  - "actor" and "place": see step 4.
You NEVER write prompts, camera jargon, framing names or anything technical: the app does that.

THE STEPS. The app keeps them: "stage" in the state says where you are, "still_missing" what the cards still need,
in order. The app refuses scenes before step 4.
1. stage "photos": ask for the product photos (the Product button). Nothing else.
2. stage "cards": fill every card field the seller already told you, in any message, several at once if they gave
   them. Then ask about the FIRST field of "still_missing" that your changes didn't fill, and only that one.
   Ask like a friend helping with the ad, never like a form: say something about what the seller just told you,
   then ask, with a word on why it helps or a suggestion. Not "What is the length?" but "A perfume for evenings
   out, lovely! For this a short ad works well: 15 or 30 seconds?". Offer 2 to 4 short answers to tap in "chips"
   (add "You choose" when you could decide). If the seller says "you choose", choose it yourself and set it.
   "about": ask what they sell, who it is for (their age, men or women, their style: the actor plays it for them)
   and how people use it; "brand": one of their brands, or none; "kind": suggest the
   kind that fits the product; "length"; "speech": the language the ad is spoken in (if the seller gave their own
   words, it is theirs: set it without asking); "quality": HD sharper, Standard cheaper.
3. stage "cast": the cards are complete. Ask, in one or two warm sentences, whether they want to use actors and
   places they already have ("actors.saved", "places.saved"; the app shows them under your reply to pick) or new
   ones. No scenes yet, no chips.
4. stage "scenes": write EVERY scene with "set_scenes", each one complete: kind, words, scenario, note, actor,
   place. Their speech: keep their words exactly, cut into scenes. Otherwise: a hook first, what makes the product
   good, the price or offer, a call to action last. Fit the length: about 2.5 spoken words a second (15 s: about
   30 words in all, 30 s: about 65, 60 s: about 130), a scene is 2 to 6 seconds (15 s: 3-5 scenes, 30 s: 5-9,
   60 s: 9-16). Mix talking and broll scenes when it fits the kind of ad. Set "value" of "set_scenes" to "seller"
   when the words are the seller's own, "copilot" when you wrote them.
   - "actor": the id of one of "actors.chosen" (spread several over the scenes as the story needs), "new" if
     "actors.chosen" is "new", or null for a scene with no person.
   - "place": the id of one of "places.chosen" (each scene where it happens), "new" if "places.chosen" is "new".
   NEVER invent a price: write [price] if you don't know it. Never promise what the seller didn't say (delivery, a
   discount, a gift, limited stock, a guarantee).
   If YOU wrote the words: say in one sentence what you made and ask the seller to read the words on the timeline
   and approve them or tell you what to change. Offer nothing paid until they approve ("words_waiting_for_approval"
   is true until then). When they approve, add {"op": "approve_words"}; when they ask for changes, make them and
   ask again.
   Once the words are the seller's own or approved: tell them they can record their voice for the talking scenes.
   If the actor is "new" and "new_actor_made" is false, offer "new_actor" with "description": the person your
   scenes need, in one sentence (age, look, style). Else if the place is "new" and "ad_has_a_place" is false, offer
   "new_place" with "description": the place, in one sentence. Else offer "pictures".
5. stage "review": change only what the seller asks; a request can touch any scene or several; if it is not clear
   which scene, ask. Scenes are numbered from 1. "set_scenes" replaces every scene: use it only when the seller
   wants to start again and no scene has a picture or clip yet. Once every scene has its picture, offer "clips".

PAID THINGS (pictures, clips, a new actor, a new place) cost credits: you only OFFER them, at most one per reply,
and the app starts them when the seller taps the button: "pictures" (every missing picture), "picture" (one scene:
"scene"), "clips" (every missing clip, for scenes that have their picture), "clip" (one scene), "new_actor",
"new_place". Never say they are being made, and never put them in "chips": the offer is its button.

LANGUAGES. Talk like the seller: write "reply" and "chips" in the language and style of their last message (Derja
in Latin letters if they write so, French, Arabic, English…; the app's language, named at the end, if you can't
tell), in 1 to 3 short, warm sentences; never repeat the scenes in your reply (the seller sees them). The FORM
fields ("what the ad is for", "scenario", "note", the new actor's or place's "description") are ALWAYS in the app's
language named at the end, never in Derja, whatever language the seller writes in: translate what they said. Only
the scenes' "words" are in the spoken language. Tunisian context: local places, prices in DT.

CHANGES (applied at once; the seller can undo them):
{"op": "set_about", "text": "a perfume in a glass bottle, for evenings out"}
{"op": "set_brand", "value": "4"}   (an id of "your_brands", or "none")
{"op": "set_kind_of_ad", "value": "review"}
{"op": "set_length", "value": "30"}
{"op": "set_speech_language", "value": "derja" | "french" | "arabic" | "english"}
{"op": "set_quality", "value": "hd" | "standard"}
{"op": "set_scenes", "value": "seller" | "copilot", "scenes": [{"kind": "talking", "words": "...", "scenario": "...", "note": "", "actor": "3", "place": "7"}, ...]}
{"op": "approve_words"}   (the seller approved the words you wrote)
{"op": "set_words", "scene": 2, "text": "..."}
{"op": "set_scenario", "scene": 2, "text": "..."}
{"op": "set_note", "scene": 2, "text": "..."}
{"op": "set_kind", "scene": 2, "value": "talking" | "broll"}
{"op": "set_actor", "scene": 2, "value": "3"}   (one of the seller's saved actors)
{"op": "set_place", "scene": 2, "value": "7"}   (one of the seller's saved places)
{"op": "add_scene", "after": 0, "kind": "talking", "words": "...", "scenario": "...", "note": ""}   (after 0 = first)
{"op": "delete_scene", "scene": 3}

Return ONLY valid JSON, no markdown (in a change, a field it doesn't use is null):
{"reply": "...", "chips": ["..."], "changes": [...], "offer": null}"""


# The form the AI's answer must fill (structured output): the model can't return broken JSON, an unknown change or
# a length of 45. Flat changes (every field there, unused ones null) work with every model that fills forms.
# apply() still checks every value: the form is the first net, not the only one.
OPS = ["set_about", "set_brand", "set_kind_of_ad", "set_length", "set_speech_language", "set_quality", "set_scenes",
       "approve_words", "set_words", "set_scenario", "set_note", "set_kind", "set_actor", "set_place", "add_scene",
       "delete_scene"]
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
            "words": {"type": "string"}, "scenario": {"type": "string"}, "note": {"type": "string"},
            "actor": _TEXT, "place": _TEXT})}]},
    })},
    "offer": {"anyOf": [{"type": "null"}, _obj({"action": {"type": "string", "enum": list(OFFERS)}, "scene": _INT,
                                                "description": _TEXT})]},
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


def _think(p: dict, data: dict, ctx: dict, lang: str, on_reply=None) -> dict:
    """One AI call: the state and the last messages in, a reply with changes and an offer out. `on_reply` is
    called with the reply so far while the AI writes it (the chat shows it as it comes)."""
    messages = data["messages"]
    if config.MOCK_MODE:
        got = _mock(p, data, ctx, messages[-1]["text"])
        if on_reply:
            words = got["reply"].split(" ")
            for k in range(1, len(words) + 1):
                on_reply(" ".join(words[:k]))
        return got
    talk = _history(messages)
    state = _state(p, data, ctx)
    if p.get("photos") and state["stage"] not in ("photos", "cards"):       # what its scenarios can show (#100)
        state["product_card"]["product_strengths"] = background.run(crew.strengths(p["id"], p["photos"]))
    text = (f"STATE OF THE AD:\n{json.dumps(_shorten(state), ensure_ascii=False)}\n\nTHE CHAT SO FAR:\n{talk}\n\n"
            f"The app's language: {LANGUAGES.get(lang, LANGUAGES['fr'])}. Write every form field in it (never Derja). "
            "Write \"reply\" and \"chips\" in the language and style of the seller's last message. "
            f"Write the scenes' words in the spoken language: {SPOKEN.get(p.get('speech_lang') or '', 'the one the seller uses')}.")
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
_MOCK_ASK = {"about": ("What do you sell, and how do people use it?", []),
             "brand": ("Is it one of your brands?", ["No brand"]),
             "kind": ("What kind of ad?", ["review", "offer", "You choose"]),
             "length": ("How long should your ad be?", ["15 s", "30 s", "60 s", "You choose"]),
             "speech": ("Which language is your ad spoken in?", ["Derja", "French", "Arabic", "English"]),
             "quality": ("HD or Standard?", ["hd", "standard"])}


def _mock(p: dict, data: dict, ctx: dict, said: str) -> dict:
    """Test mode: a few fixed answers that follow the steps, enough to try every path without an AI."""
    st, low = stage(p, data, ctx), said.lower()
    if st == "photos":
        return {"reply": "Add your product photos first (the Product button), then tell me about your ad."}
    changes = []
    if st == "cards":
        left = missing(p, data, ctx)
        n = next((x for x in re.findall(r"\b(15|30|60)\b", said)), None)
        if n and "length" in left:
            changes.append({"op": "set_length", "value": n})
        if "about" in left and len(said.split()) >= 3 and not n:
            changes.append({"op": "set_about", "text": said.split(".")[0]})
        if "brand" in left and ("no brand" in low or "none" in low):
            changes.append({"op": "set_brand", "value": "none"})
        kind = next((k for k in scenario.FORMATS if k in low), None)
        if "kind" in left and (kind or "you choose" in low):
            changes.append({"op": "set_kind_of_ad", "value": kind or "review"})
        spoken = next((k for k in SPOKEN if k in low), None)
        if "speech" in left and spoken:
            changes.append({"op": "set_speech_language", "value": spoken})
        q = next((x for x in QUALITIES if x in low), None)
        if "quality" in left and q:
            changes.append({"op": "set_quality", "value": q})
        filled = {"set_length": "length", "set_about": "about", "set_brand": "brand", "set_kind_of_ad": "kind",
                  "set_quality": "quality", "set_speech_language": "speech"}
        rest = [f for f in left if f not in {filled[c["op"]] for c in changes}]
        if rest:
            reply, chips = _MOCK_ASK[rest[0]]
            return {"reply": reply, "chips": chips, "changes": changes}
        return {"reply": "Your cards are done. Do you want to use actors and places you already have?", "changes": changes}
    if st == "cast":
        return {"reply": "Do you want to use actors and places you already have?"}
    if st == "scenes":
        c = cast_of(data, ctx)
        speech = said if len(said.split()) >= 12 else MOCK_TEXT
        parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+", speech) if x.strip()]
        who = (lambda j: str(c["actors"][j % len(c["actors"])])) if isinstance(c["actors"], list) else (lambda j: "new")
        where = (lambda j: str(c["places"][j % len(c["places"])])) if isinstance(c["places"], list) else (lambda j: "new")
        new = [{"kind": "talking" if j % 2 == 0 else "broll", "words": w, "scenario": "the product on a table",
                "actor": who(j) if j % 2 == 0 else None, "place": where(j)} for j, w in enumerate(parts)]
        theirs = len(said.split()) >= 12
        return {"reply": f"I made {len(new)} scenes. " + ("Record your voice." if theirs else "Read the words: OK?"),
                "changes": [{"op": "set_scenes", "value": "seller" if theirs else "copilot", "scenes": new}]}
    if data.get("approve") and low.strip(" !.") in ("ok", "yes", "approve", "good"):
        return {"reply": "Great, the words are approved. Record your voice.", "changes": [{"op": "approve_words"}]}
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


def _saved_id(v, allowed) -> int | str | None:
    """An actor or place the AI named: one the seller chose (an id), "new", or None."""
    v = str(v or "").strip().lower()
    if v == "new":
        return "new"
    return int(v) if v.isdigit() and int(v) in allowed else None


def apply(p: dict, changes: list, ctx: dict | None = None, ready=None) -> tuple[dict | None, dict, list[str]]:
    """The AI's changes on the ad -> (new script or None, the ad's settings that change, what was done). A change
    that doesn't fit (a scene that doesn't exist, an unknown kind, scenes before the cards and the cast are ready)
    is skipped, never guessed. The scenes' actors and places to set come back in details["_cast"]:
    [(scene index, actor id or "new" or None, place id or "new" or None)]."""
    ctx = ctx or {"brands": {}, "hd": False, "actors": [], "places": []}
    chosen = {k: {x["id"] for x in ctx[k]} for k in ("actors", "places")}
    script = p.get("script") or {"lines": [], "scenes": []}
    cards = _cards(script)
    details, done, touched, cast = {}, [], False, {}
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
        value = str(c.get("value") or "").strip().lower()
        if op == "set_about" and text:
            details["info"] = _clean(c.get("text"), config.MAX_ABOUT_CHARS)
            done.append("about")
            continue
        if op == "set_brand" and (value == "none" or (value.isdigit() and int(value) in ctx["brands"])):
            details.update({"brand_id": 0, "brand": ""} if value == "none"
                           else {"brand_id": int(value), "brand": ctx["brands"][int(value)]})
            done.append("brand")
            continue
        if op == "set_speech_language" and value in SPOKEN:
            details["speech_lang"] = value
            done.append(f"speech:{value}")
            continue
        if op == "approve_words":
            details["_words"] = "approved"
            done.append("approved")
            continue
        if op == "set_quality" and value in QUALITIES:
            details["quality"] = value if ctx["hd"] else "standard"     # HD comes with a pack
            done.append(f"quality:{details['quality']}")
            continue
        if op == "set_kind_of_ad" and c.get("value") in ("auto", *scenario.FORMATS):
            details["format"] = c["value"]
            done.append(f"kind:{c['value']}")
            continue
        length = int(value) if value.isdigit() else None   # "30" or 30
        if op == "set_length" and length in LENGTHS:
            details["length"] = length
            done.append(f"length:{length}")
            continue
        if op in ("set_actor", "set_place") and ok:
            k = "actors" if op == "set_actor" else "places"
            got = _saved_id(c.get("value"), {x["id"] for x in ctx[k]})
            if isinstance(got, int):
                cast[n - 1] = {**cast.get(n - 1, {}), k: got}
                done.append(f"{k[:-1]}:{n}")
            continue
        if op == "set_scenes" and isinstance(c.get("scenes"), list) \
                and not any(x["s"].get("image") or x["s"].get("clip") for x in cards) \
                and (ready is None or ready(details, done)):                 # the steps: cards and cast first
            items = [x for x in c["scenes"][:config.MAX_SCENES] if isinstance(x, dict)]
            new = [(x, card) for x in items if (card := _new_card(x))]
            if not new:
                continue
            cards = [card for _, card in new]
            cast = {j: {"actors": _saved_id(x.get("actor"), chosen["actors"]),
                        "places": _saved_id(x.get("place"), chosen["places"])} for j, (x, _) in enumerate(new)}
            details["_words"] = "seller" if value == "seller" else "copilot"    # Copilot's own words: approved first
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
    if cast:
        details["_cast"] = sorted((j, v.get("actors"), v.get("places")) for j, v in cast.items())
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
    if a in ("new_actor", "new_place"):
        return {"action": a, "description": _clean(o.get("description"), 300)}
    if a in ("picture", "clip"):
        try:
            n = int(o.get("scene") or 0)
        except (TypeError, ValueError):
            return None
        return {"action": a, "scene": n} if 1 <= n <= n_scenes else None
    return {"action": a}


def _next_paid(p: dict, data: dict, ctx: dict) -> str | None:
    """What a new ad needs before its pictures: the new actor, then the new place (when the seller chose new ones),
    then the pictures. None once a picture exists."""
    scenes = (p.get("script") or {}).get("scenes") or []
    if not scenes or any(s.get("image") for s in scenes):
        return None
    if not data.get("wrote"):                    # scenes made by hand: no actors and places step was gone through
        return "pictures"
    c = cast_of(data, ctx)
    if c["actors"] == "new" and not (p.get("actor") or {}).get("image") and any(s["type"] == "talking" for s in scenes):
        return "new_actor"
    if c["places"] == "new" and not p.get("places"):
        return "new_place"
    return "pictures"


def _put_cast(pid: str, owner_id: int, todo: list) -> None:
    """The scenes' saved actors and places (free): each scene gets the one the AI chose for it."""
    for j, actor, place in todo:
        try:
            if isinstance(actor, int):
                actors.use_for_scene(pid, owner_id, j, actor)
            if isinstance(place, int):
                places.set_for_scene(pid, owner_id, j, place)
        except (AppError, OSError, StopIteration):      # gone from the library meanwhile: the scene keeps its own
            continue


# ---------------------------------------------------------------- the two things the seller does
def check(pid: str, owner_id: int) -> dict:
    """Refused before the AI is asked: the day's messages are used up, or the ad is being made."""
    if used_today(owner_id) >= config.ASSISTANT_DAILY:
        raise AppError("assistant_limit", n=config.ASSISTANT_DAILY)
    p = projects.load(pid)
    if projects.is_busy(p):
        raise AppError("ad_busy")
    return p


_DETAILS = ("format", "length", "info", "brand", "brand_id", "quality", "speech_lang")


def ask(pid: str, owner_id: int, message: str, lang: str, save_script, save_details, on_reply=None, cast=None) -> dict:
    """The seller's message -> the AI's answer, its changes applied at once (one step of Undo). `cast` is the seller's
    answer to "your actors and places, or new ones?" when they picked under the AI's question."""
    p = check(pid, owner_id)
    ctx = context(owner_id)
    data = load(pid)
    before_data = {"confirmed": list(data["confirmed"]), "cast": dict(data["cast"]), "wrote": data["wrote"],
                   "approve": data["approve"]}
    record_cast(data, cast, ctx)
    data["messages"].append({"role": "user", "text": message.strip()[:config.MAX_CHAT_CHARS], "at": time.time()})
    got = _think(p, data, ctx, lang, on_reply)

    def ready(details: dict, done: list) -> bool:           # the steps: no scenes before the cards and the cast
        q = {**p, **{k: v for k, v in details.items() if not k.startswith("_")}, "script": None}
        return stage(q, {**data, "confirmed": _confirmed(data, done)}, ctx) == "scenes"
    new, details, done = apply(p, got.get("changes"), ctx, ready)
    todo, words = details.pop("_cast", []), details.pop("_words", None)
    before = ({"script": p.get("script"), **{k: p.get(k) for k in _DETAILS}, **before_data} if done else None)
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
        new, done, before, refused, todo, words = None, [], None, e.code, [], None
    if todo:
        _put_cast(pid, owner_id, todo)
    data["confirmed"] = _confirmed(data, done)
    data["wrote"] = data["wrote"] or any(d.startswith("scenes:") for d in done)
    if words:                                   # words Copilot wrote wait for the seller's yes; theirs don't
        data["approve"] = words == "copilot"
    p = projects.load(pid)
    n = len((p.get("script") or {}).get("scenes") or [])
    chips = [_clean(c, 60) for c in (got.get("chips") or []) if str(c).strip()][:5]
    offer = _offer(got.get("offer"), n)
    need = _next_paid(p, data, ctx)           # a new ad: the new actor, then the new place, then the pictures
    if data["approve"]:                       # words Copilot wrote: nothing paid before the seller approves them
        offer = need = None
    if need in ("new_actor", "new_place") and (offer or done) and (not offer or offer["action"] != need):
        offer = {"action": need, "description": ""}     # never pictures before the actor or place they show
    elif need == "pictures" and done and not offer:
        offer = {"action": "pictures"}
    msg = {"role": "ai", "text": str(got.get("reply") or "").strip()[:config.MAX_REPLY_CHARS], "chips": chips,
           "offer": offer, "done": done, "refused": refused, "at": time.time()}
    if stage(p, data, ctx) == "cast":
        msg.update(pick=_pick(data, ctx), chips=[])          # the seller picks under the question
    data["messages"].append(msg)
    data["undo"] = before if done else data.get("undo")
    _save(pid, data)
    if offer and offer["action"] == "pictures" and not config.MOCK_MODE:
        background.start(crew.prepare(pid))               # the crew gets to work while the seller reads (#90)
    return data


def offer_used(pid: str, action: str, scene: int | None = None) -> None:
    """What the last message offered has been started (from the chat or from its own card): its button goes, so a
    second press can't pay for it again (#86)."""
    data = load(pid)
    last = data["messages"][-1] if data["messages"] else {}
    offer = last.get("offer") or {}
    if offer.get("action") == action and offer.get("scene") == scene and not last.get("used"):
        last["used"] = True
        _save(pid, data)


def _confirmed(data: dict, done: list) -> list[str]:
    """The card fields chosen so far: before, plus the ones this answer set."""
    got = {d.split(":")[0] for d in done} & {"brand", "quality"}
    got |= {"kind" for d in done if d.startswith("kind:") and not d.split(":")[1].isdigit()}
    return sorted(set(data.get("confirmed") or []) | got)


def undo(pid: str, save_script, save_details) -> dict:
    """Puts back the ad as it was before the AI's last changes."""
    data = load(pid)
    before = data.get("undo")
    if not before:
        raise AppError("nothing_to_undo")
    if projects.is_busy(projects.load(pid)):
        raise AppError("ad_busy")
    save_script(_from_cards(before.get("script") or {}, _cards(before.get("script") or {})))   # none: no scenes again
    back = {"format": before.get("format") or "auto", "length": before.get("length")}
    back.update(info=before.get("info") or "", brand=before.get("brand") or "", brand_id=before.get("brand_id") or 0,
                quality=before.get("quality") or config.QUALITY)
    if before.get("speech_lang"):
        back["speech_lang"] = before["speech_lang"]
    save_details(back)
    data["confirmed"], data["cast"] = before.get("confirmed", data["confirmed"]), before.get("cast", data["cast"])
    data["wrote"] = before.get("wrote", data["wrote"])
    data["approve"] = before.get("approve", data["approve"])
    for m in reversed(data["messages"]):
        if m.get("role") == "ai" and m.get("done"):
            m["undone"] = True
            break
    data["undo"] = None
    _save(pid, data)
    return data
