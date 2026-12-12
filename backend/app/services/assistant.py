"""The assistant (#54, #55): the seller talks to the AI, which fills the ad for them.

It is phase 1 of the AI (#50): it only fills what the seller sees and can change on the screens: the kind of
ad, and each scene's words, kind and scenario. It asks short questions with answers to tap, and it never writes
prompts (phase 2, prompts.english, does that when a picture or video is made).

Its changes land at once, with one step of Undo. Anything that costs credits (planning the scenes from a text,
pictures, clips) is never done by it: it offers it, as a button with its price, and the seller taps it.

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
OFFERS = ("plan", "pictures", "picture", "clips", "clip")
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


def used_today(owner_id: int) -> int:
    """The seller's messages since midnight (server time), over all their ads."""
    t = time.localtime()
    midnight = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    return sum(1 for pid in repo.ids_for_owner(owner_id) for m in load(pid)["messages"]
               if m.get("role") == "user" and m.get("at", 0) >= midnight)


# ---------------------------------------------------------------- what the AI sees: only the visible fields
def _state(p: dict, scene: int | None) -> dict:
    sc = p.get("script") or {"lines": [], "scenes": []}
    lines, scenes = sc.get("lines") or [], sc.get("scenes") or []
    actor = (p.get("actor") or {}).get("image")
    return {
        "product_photos": len(p.get("photos") or []),
        "brand": p.get("brand") or "",
        "kind_of_ad": p.get("format") or "auto",
        "kinds_of_ad": ["auto", *scenario.FORMATS],
        "actor_chosen": bool(actor),
        "scenes": [{"n": j + 1, "kind": s["type"],
                    "words": lines[s["line"]]["text"] if s.get("line") is not None and s["line"] < len(lines) else "",
                    "scenario": s.get("motion_prompt") or "",
                    "has_picture": bool(s.get("image")), "has_clip": bool(s.get("clip"))}
                   for j, s in enumerate(scenes)],
        "selected_scene": scene,
    }


SYSTEM = """You are the assistant inside chouflyAd, an app where Tunisian sellers make short vertical video ads
(9:16, about 15 to 40 seconds) for their products. The seller talks to you instead of filling forms: you fill the
ad for them, step by step, and they check and change what you did.

WHAT YOU CAN FILL (only what the seller sees on the screen; nothing else exists for you):
- the kind of ad: one of "kinds_of_ad" in the state;
- each scene: its words (what is said out loud, in the seller's Derja), its kind ("talking": the person says the
  words to the camera; "broll": a shot of the product, a place or anything, with the voice over it) and its
  scenario (one or two short sentences: what we see and what happens, in the seller's language).
You NEVER write prompts, camera jargon, framing names, labels or anything technical: the app does that later.

HOW YOU WORK:
- Reply in the seller's language (the one asked at the end, or the one they write in), in 1 to 3 short, warm
  sentences. Tunisian context: Derja, local places, prices in DT.
- Ask ONE short question at a time, and give 2 to 5 answers to tap in "chips" (add "You choose" when it fits).
  Never ask more than 3 questions in a row before you make something.
- No product photo yet: ask for the product photos first (they add them with the Product button); nothing else.
- No scenes yet: get the ad's voice text. Either the seller gives theirs (use their words exactly), or you write
  one for them in Derja (Latin letters, the way Tunisians write online), 25 to 40 seconds: a hook, what makes the
  product good, the price or the offer, a call to action. NEVER invent a price: ask for it, or write [price].
  Show the text in your reply, then offer {"action": "plan", "text": "<the whole text>"}: the app cuts it into
  scenes with their scenarios.
- Scenes exist: change only what is asked. A request can touch any scene, or several. If it is not clear which
  scene the seller means, ask. Scenes are numbered from 1.
- Anything that costs credits is an OFFER, never a change, and at most one per reply: "plan" (cut a text into
  scenes), "pictures" (every missing picture), "picture" (one scene: "scene"), "clips" (every missing clip),
  "clip" (one scene). Offer the next useful step when the seller seems happy (e.g. pictures once the scenes are
  good).

CHANGES (applied at once; the seller can undo them):
{"op": "set_kind_of_ad", "value": "try_on"}
{"op": "set_words", "scene": 2, "text": "..."}
{"op": "set_scenario", "scene": 2, "text": "..."}
{"op": "set_kind", "scene": 2, "value": "talking" | "broll"}
{"op": "add_scene", "after": 0, "kind": "talking", "words": "...", "scenario": "..."}   (after 0 = first)
{"op": "delete_scene", "scene": 3}

Return ONLY valid JSON, no markdown:
{"reply": "...", "chips": ["..."], "changes": [...], "offer": null}"""


def _think(p: dict, messages: list[dict], scene: int | None, lang: str) -> dict:
    """One AI call: the state and the last messages in, a reply with changes and an offer out."""
    if config.MOCK_MODE:
        return _mock(p, messages[-1]["text"], scene)
    talk = "\n".join(f"{'SELLER' if m['role'] == 'user' else 'YOU'}: {m.get('text', '')}"
                     for m in messages[-HISTORY:])
    text = (f"STATE OF THE AD:\n{json.dumps(_state(p, scene), ensure_ascii=False)}\n\nTHE CHAT SO FAR:\n{talk}\n\n"
            f"Write your reply in {LANGUAGES.get(lang, LANGUAGES['fr'])} (the scenes' words stay in Derja).")
    photos = [projects.pdir(p["id"]) / ph for ph in (p.get("photos") or [])[:3]]
    answer, usage, rid = llm.chat(SYSTEM, text, photos, max_tokens=3000)
    costs.llm_call(p["id"], "assistant", usage, rid)
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
    except ValueError:
        got = {}
    return got if isinstance(got, dict) and got.get("reply") else {"reply": answer.strip()[:600]}


def _mock(p: dict, said: str, scene: int | None) -> dict:
    """Test mode: a few fixed answers, enough to try every path without an AI."""
    scenes = (p.get("script") or {}).get("scenes") or []
    if not p.get("photos"):
        return {"reply": "Add your product photos first (the Product button), then tell me about your ad."}
    if not scenes:
        if len(said.split()) >= 12:
            return {"reply": "Here is your text. Shall I cut it into scenes?", "offer": {"action": "plan", "text": said}}
        if "for me" in said.lower() or "pour moi" in said.lower():
            text = ("Chouf hedha! El produit elli kol chay fih mezyen, qualite w confort. "
                    "Soumou [price] DT barka. Commandi tawa w ma tfawethech!")
            return {"reply": f"Here is a text for your ad:\n\n{text}\n\nShall I cut it into scenes?",
                    "offer": {"action": "plan", "text": text}}
        return {"reply": "What kind of ad do you want?", "chips": ["Make the ad for me", "I have my text", "You choose"]}
    j = scene if scene else 1
    return {"reply": f"Done: scene {j} changed.",
            "changes": [{"op": "set_scenario", "scene": j, "text": said}],
            "offer": {"action": "picture", "scene": j}}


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
            "meaning": "", "emotion": "", "shot": "", "cue": "", "camera": "", "setting": "", "subtitles": True}


def apply(p: dict, changes: list) -> tuple[dict | None, str | None, list[str]]:
    """The AI's changes on the ad -> (new script or None, new kind of ad or None, what was done). A change that
    doesn't fit (a scene that doesn't exist, an unknown kind) is skipped, never guessed."""
    script = p.get("script") or {"lines": [], "scenes": []}
    cards = _cards(script)
    fmt, done, touched = None, [], False
    for c in changes if isinstance(changes, list) else []:
        if not isinstance(c, dict):
            continue
        op = c.get("op")
        try:
            n = int(c.get("scene") or 0)
        except (TypeError, ValueError):
            n = 0
        ok = 1 <= n <= len(cards)
        text = re.sub(r"\s+", " ", str(c.get("text") or "")).strip()
        if op == "set_kind_of_ad" and c.get("value") in ("auto", *scenario.FORMATS):
            fmt = c["value"]
            done.append(f"kind:{fmt}")
        elif op == "set_words" and ok and text:
            cards[n - 1]["text"] = text[:500]
            done.append(f"words:{n}")
        elif op == "set_scenario" and ok:
            cards[n - 1]["s"]["motion_prompt"] = text[:1000]
            done.append(f"scenario:{n}")
        elif op == "set_kind" and ok and c.get("value") in ("talking", "broll"):
            s = cards[n - 1]["s"]
            if s["type"] != c["value"]:
                s.update(type=c["value"], image_prompt="", shot="")       # a new kind of shot: its picture changes
                done.append(f"kind:{n}")
        elif op == "add_scene" and c.get("kind") in ("talking", "broll") and len(cards) < 40 \
                and (c["kind"] == "broll" or str(c.get("words") or "").strip()):      # a talking scene says something
            try:
                at = max(0, min(int(c.get("after") or 0), len(cards)))
            except (TypeError, ValueError):
                at = len(cards)
            s = _blank(c["kind"])
            s["motion_prompt"] = re.sub(r"\s+", " ", str(c.get("scenario") or "")).strip()[:1000]
            cards.insert(at, {"s": s, "text": re.sub(r"\s+", " ", str(c.get("words") or "")).strip()[:500]})
            done.append(f"add:{at + 1}")
        elif op == "delete_scene" and ok and len(cards) > 1:          # an ad keeps at least one scene
            cards.pop(n - 1)
            done.append(f"delete:{n}")
        else:
            continue
        touched = touched or op != "set_kind_of_ad"
    return (_from_cards(script, cards) if touched else None), fmt, done


def _offer(o, n_scenes: int) -> dict | None:
    if not isinstance(o, dict) or o.get("action") not in OFFERS:
        return None
    a = o["action"]
    if a == "plan":
        text = str(o.get("text") or "").strip()
        return {"action": a, "text": text[:6000]} if text else None
    if a in ("picture", "clip"):
        try:
            n = int(o.get("scene") or 0)
        except (TypeError, ValueError):
            return None
        return {"action": a, "scene": n} if 1 <= n <= n_scenes else None
    return {"action": a} if n_scenes else None


# ---------------------------------------------------------------- the two things the seller does
def ask(pid: str, owner_id: int, message: str, scene: int | None, lang: str, save_script, save_format) -> dict:
    """The seller's message -> the AI's answer, its changes applied at once (one step of Undo)."""
    if used_today(owner_id) >= config.ASSISTANT_DAILY:
        raise AppError("assistant_limit", n=config.ASSISTANT_DAILY)
    p = projects.load(pid)
    if projects.is_busy(p):
        raise AppError("ad_busy")
    data = load(pid)
    data["messages"].append({"role": "user", "text": message.strip()[:2000], "scene": scene, "at": time.time()})
    got = _think(p, data["messages"], scene, lang)
    new, fmt, done = apply(p, got.get("changes"))
    before = {"script": p.get("script"), "format": p.get("format") or "auto"} if done else None
    refused = ""
    try:
        if new is not None:
            save_script(new)
        if fmt:
            save_format(fmt)
    except AppError as e:              # the changes don't make a valid ad: nothing is changed, the seller is told
        new, fmt, done, before, refused = None, None, [], None, e.code
    n = len((new or p.get("script") or {}).get("scenes") or [])
    chips = [re.sub(r"\s+", " ", str(c)).strip()[:60] for c in (got.get("chips") or []) if str(c).strip()][:5]
    data["messages"].append({"role": "ai", "text": str(got.get("reply") or "").strip()[:3000], "chips": chips,
                             "offer": _offer(got.get("offer"), n), "done": done, "refused": refused, "at": time.time()})
    data["undo"] = before if done else data.get("undo")
    _save(pid, data)
    return data


def undo(pid: str, save_script, save_format) -> dict:
    """Puts back the ad as it was before the AI's last changes."""
    data = load(pid)
    before = data.get("undo")
    if not before:
        raise AppError("nothing_to_undo")
    if projects.is_busy(projects.load(pid)):
        raise AppError("ad_busy")
    save_script(_from_cards(before.get("script") or {}, _cards(before.get("script") or {})))   # none: no scenes again
    save_format(before.get("format") or "auto")
    for m in reversed(data["messages"]):
        if m.get("role") == "ai" and m.get("done"):
            m["undone"] = True
            break
    data["undo"] = None
    _save(pid, data)
    return data
