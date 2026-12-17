"""The production crew behind every ad (#90): like on a real shoot, each role decides one thing and a later role can't
change it. They share one shot list, kept with the ad (prompts.json).

  the product's photos -> product_look: what is sold, where it is worn, what the photos show (asked once)
  DIRECTOR   the whole ad at once, shot by shot: the feeling, the eyes, each hand, the body, the framing, the camera
  CAMERAMAN  turns one shot into the prompt of the picture model and of the video model; decides nothing
  CHECKER    reads those prompts against the shot and the seller's forms; a problem sends them back once
  INSPECTOR  compares each made picture with the product's photos, before the video is paid: the seller is warned

The Writer is Copilot (services/assistant.py). Our must-haves (the scene's own actor and place, the product as in its
photos, 9:16, no text) are added after them by code (services/prompts.py), whatever the AIs wrote.

Nothing is paid twice: a shot is directed again only when its own scene, the product or the instructions change; the
other shots are then shown to the director as locked. In test mode, or if a role fails, the scene's fields go as
typed: a picture is never refused because of an AI here.
"""
import asyncio
import hashlib
import json
import logging
import re
import weakref

from ..infrastructure import config
from . import background, costs, llm, projects, prompts

log = logging.getLogger("choufly.crew")

_STR = {"type": "string"}


def _obj(props: dict) -> dict:
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


# ---------------------------------------------------------------- the product, seen once
WORN_ON = ("upper body", "legs", "whole body", "feet", "head or face", "carried", "not worn")
PRODUCT_LOOK_ASK = """You look at the photos of one product for the crew of a short video ad. Say only what the photos
show, in clear English:
- "what": the product in a few words ("black baggy track trousers").
- "worn_on": where people wear it: "upper body", "legs", "whole body", "feet", "head or face", "carried" (a bag, a
  watch, jewellery on the hand), or "not worn" (a perfume, a phone, food, furniture...).
- "details": its shape, colours, materials and every distinctive detail with exactly where it is, 30-70 words.
- "sides": which sides are seen ("front only", "front and back"...).
- "strengths": 1 to 3, the most important first: what makes a buyer want THIS product and not another one, that a camera
  can show in these photos: a line of the design, a cut, a material, a closure, a colour. Not its price, not a promise.
  "what": a few words ("the light grey line that curves down each leg"). "begins" and "ends": from where to where on the
  product, so that a camera could follow it ("outer side of the thigh, at the height of the hand" to "the hem, above
  the shoe"); the same place twice for something small."""
_DETAIL = _obj({"what": _STR, "begins": _STR, "ends": _STR})
_PRODUCT = _obj({"what": _STR, "worn_on": {"type": "string", "enum": list(WORN_ON)}, "details": _STR, "sides": _STR,
                 "strengths": {"type": "array", "items": _DETAIL}})


# ---------------------------------------------------------------- the director
FRAMINGS = {"talking": ("close", "medium", "knees", "seated"), "broll": ("product", "close", "medium", "full")}
GLIDES = ("follow", "reveal", "approach")          # camera moves filmed between two images cut from the same picture
MOVES = ("static", "slow push-in", "slow pull-out", "slow pan", "handheld")
DIRECTOR_ASK = """You are the director of a short vertical (9:16) video ad for a Tunisian seller. The scenes are written
and cut: you decide how they are PLAYED and FILMED, all of them together, as one ad. AI models will film it from your
shot list, so every line must be concrete enough for an actor who can't ask you a question.

You get a JSON object, in any language (Tunisian Derja, French, Arabic, English). "ad": its kind, idea and brand. "scenes", in
order, each with: "kind" ("talking": a person speaks to the camera, lips synced on the seller's voice; "broll": nobody
speaks on screen, a voice may go over it), "said" (the words), "action" (the scenario), "pose"/"detail"/"spot"/"mood"/
"note" (what the seller asked for), "who" (the actor), "wearing", "place" and "place_seen" (what the place's photo
shows: trust it), "product" (what the seller says) and "product_seen" (what its photos show: trust it), "seconds",
"framing"/"camera" when the seller chose them. "starts_from": this scene is filmed from the same first picture as that
scene. "follows": it continues from the last frame of that scene. "locked": a shot already filmed, yours from before:
return it unchanged and make the others fit it.

HOW TO THINK
1. Read the whole ad first. "line": in one sentence, what the viewer feels from the hook to the call to action.
2. Cast the "character": who this actor plays, so that the people who buy THIS product recognise one of their own.
   Deduce it from the product, who it is for, the brand, the words and the actor's own look. 30-60 words on how they
   carry themselves: posture, how they stand, energy, how they move their hands, how they smile. Someone selling gym
   or street wear to men who train stands planted and square, chest open, shoulders back; few gestures, short and
   firm; a small sure smile, calm, a deep steady look. A mother, a chef, a make-up artist or a craftsman each carry
   themselves differently. EVERY shot plays this one character. When "character" is given, it is already filmed: keep
   it word for word.
   Never the generic influencer body unless the character is really like that: weight on one hip, hand on the hip,
   tilted head, loose wrists, an open palm held to the camera, a secret or surprised smile.
3. Give each shot one purpose: stop the thumb, show the product, prove it, give the price, invite to buy. The energy
   goes somewhere: never the same expression or the same gesture twice in a row.
4. Play it like real people talk on a phone video: alive, as that character is, never a statue and never a theatre
   actor. Every gesture has a reason in the words, and is one that this character would make.

FOR EACH SHOT RETURN
- "scene": its number. "purpose": in a few words. "feeling": 1-3 words. "meaning": what "said" means, in natural
  English, one sentence ("" if nothing is said). Words like "send a message now" are said TO the viewer.
- "start": the very first instant, BEFORE the action: "eyes", "right_hand", "left_hand", "body" (where they stand or
  sit in the place, the angle), "face". The face is already alive, with the feeling of the first words, as this
  character shows it: never empty, it is the first image people see. With "starts_from", it is
  exactly that scene's start.
- "beats": 1 to 4 moments, in order, that play every step of the scenario. "on": the words it happens on,
  ALWAYS translated into English (never the seller's language), or the moment ("first second") when nobody speaks. "eyes", "hands", "body", "face": what each does then.
- "shows": what we see of the product in this shot, and which detail matters.
- "move" and "detail": see PRODUCT SHOTS; "none" and empty for someone who talks.
- "framing", "camera", "light" (fits the place, 2-5 words), "person": true if any part of a person is seen.
- "link": how it follows the shot before and leads to the next.

TALKING SHOTS
- The feet stay planted and the hips and shoulders face the camera from start to end: the person never turns, shifts
  onto one leg, or lifts or pushes a leg forward to show it (the product would be redrawn wrong). They point at it.
- The eyes stay on the camera the whole time, also while pointing. The face is at most three-quarter.
- FEW gestures, or it looks nervous: ONE for a line under 5 seconds, two at most for a longer one. The rest of the time
  the hands are still at the sides and the face does the work. Never give a hand a vague move ("a small nod-like
  motion"): each one is a gesture people really make (a point, a fist closing, a thumb up, an open hand offering), with
  a firm straight wrist.
- Pointing at something low (trousers, shoes) makes the model look down there and the lips are lost. So they point
  with a quick short move and the hand drops back at once, on a word that doesn't matter, never on the hook or the
  price; better, the hand opens beside the hip toward the product, the chin staying up.
- Hands: say which hand, where it starts, where it goes, what it touches or points at, where it ends. Gestures are
  BIG enough for a phone screen: the hand starts away from the product and makes a clear move of the whole forearm. A
  hand that is already on the product looks like nothing happens. One gesture a beat.
- The framing shows the face AND the product, by where it is worn: "legs" or "whole body": "knees" (from the knees
  up); "feet": "seated" on a low step, one foot forward; "upper body", "carried" or "not worn" (held at chest
  height, near the face): "medium"; "head or face": "close".
PRODUCT SHOTS ("broll")
- What is worn is shown on the person, the face out of the frame, unless the scenario says it is laid, hung or folded.
- It is never just a zoom: it SHOWS something, one strength of the product, the one the scenario names, else the one that
  fits the words said over it ("product_seen" lists them). "detail": that strength, with where it begins and ends on the
  product as the picture shows it. Two product shots of an ad don't show the same thing the same way.
- "move": how we see it. ONE thing moves.
    "follow": the camera hovers close and glides along the detail, from where it begins to where it ends: for a line, a
      seam, a shape. "reveal": it starts close on the detail, then pulls back to the whole product: to discover it.
      "approach": the whole product, then close to the detail: to end on it. In these three nobody moves.
    "action": the camera is still and the person does one everyday thing that shows the strength: two steps toward the
      camera for a wide cut, the hand that slides along a soft fabric, the bag that opens.
  Never the same move in two product shots in a row. For a scene that isn't about the product (a place, food being
  cooked...): "action", with "detail" empty.
- The first picture shows the WHOLE product ("framing": "product"), from its top to its bottom, its strength well lit and
  nothing in front of it: the camera comes close by itself. "full" only when the person walks.
ALWAYS (the AI models break these)
- Hands never pull, stretch, lift, pinch or bunch the product: it gets deformed. Use pointing, or a hand laid on it.
- Nobody turns around and the camera never goes around: any side not in the photos would be invented. "Orbit", "from
  every side" or "turns" in a scenario becomes coming slowly closer.
- Each scene keeps its own actor, clothes and place. "Clean background" or "studio" means a tidy spot of that place.
- Everything the seller asked for happens, except what these rules forbid: replace only that, keep the rest.
- No text on screen, no logos, no other people, no objects nobody mentioned."""
_FIVE = {"eyes": _STR, "right_hand": _STR, "left_hand": _STR, "body": _STR, "face": _STR}
_SHOT = _obj({
    "scene": {"type": "integer"}, "purpose": _STR, "feeling": _STR, "meaning": _STR, "start": _obj(_FIVE),
    "beats": {"type": "array", "items": _obj({"on": _STR, "eyes": _STR, "hands": _STR, "body": _STR, "face": _STR})},
    "shows": _STR, "framing": {"type": "string", "enum": ["product", "close", "medium", "knees", "seated", "full"]},
    "move": {"type": "string", "enum": ["none", "action", *GLIDES]}, "detail": _DETAIL,
    "camera": {"type": "string", "enum": list(MOVES)}, "light": _STR, "person": {"type": "boolean"}, "link": _STR})
_SHOTS = _obj({"line": _STR, "character": _STR, "shots": {"type": "array", "items": _SHOT}})


# ---------------------------------------------------------------- the cameraman
CAMERAMAN_ASK = """You are the cameraman of a short vertical video ad. The director has decided everything in "shot":
you turn it into the two prompts our AI models need, in clear English. You add no idea, drop none, change none. "facts"
are the scene's actor, clothes, place and product: use them as they are and add nothing to them.

"picture": for the image model, which makes the shot's first instant ("start") as a photo. It also gets reference
  photos of the actor and the product. One flowing paragraph of 80-150 words, in this order: who (only what
  the facts say), where in the place, the start (the face, the eyes, each hand, the body), the product as "shows"
  says, the framing and the camera's height, the light, and the look: a candid, photorealistic vertical phone photo.
  Describe only what that framing shows: no feet from the knees up, no face when it is out of the frame. Framing
  "product" is the WHOLE product, from its top edge to its bottom edge, nothing cut off, the person's face out of the
  frame: trousers from just above the waistband to the shoes, never "from the knees down", even when the "detail" is
  low or the seller asked for a close-up: the camera comes close to it in the video. No picture of
  the place is sent, so your words make it: always name its walls, its floor and their exact colours and patterns as
  "place_seen" says, the same in every shot, or the ad seems to jump from one place to another.
  Nothing from the beats: they haven't happened yet. In a "product", "close" or "medium" product shot the camera is close: of the
  place you only see the nearest wall and floor, out of focus, with their colours and patterns. Never its doors,
  arches, plants or depth there.
"video": for the video model, which starts from that photo.
  For "talking" (it lip-syncs the photo on a voice): 90-140 words and NEVER more than 1000 characters (the model
  refuses more): short plain sentences, only what is seen. The spoken words always by their English meaning. First what the person says ("meaning", in quotes)
  and the feeling, and how the shot's "character" carries himself or herself: posture, energy, hands. Then every beat, in order: 'On "...": ' and what the eyes, the hands, the body and the face do, as
  precisely as the director wrote it. End on the last pose, held.
  For "broll": 50-90 words, by the shot's "move". "follow": the camera hovers close and glides along the "detail", from
  where it begins to where it ends. "reveal": it starts very close on the "detail", then pulls back to the whole product.
  "approach": the whole product, then it comes close to the "detail". In these three the person stands still. "action":
  the camera is still, say what the person does and how the product moves with it. "none": one small, slow camera move,
  and what the shot shows is still in the frame at the end. Say how slowly, and that everything else stays still.

Never write anything about text on screen, music or sounds. "moves" are gestures added by the app right after your
"video": don't write them. When "fix" is given, your last version ("before") had these problems: correct them and
keep the rest."""
_PROMPTS = _obj({"picture": _STR, "video": _STR})


# ---------------------------------------------------------------- the checker
CHECKER_ASK = """You are the script supervisor of a short video ad: the last eyes before money is spent. You compare the
two prompts ("picture", "video") with the director's "shot", the scene's "facts" and what the seller "asked". You write
nothing new: you only list REAL problems, each with where it is and what to correct, in one sentence.

A problem is:
- the prompt contradicts the shot, the facts or the seller: another person, clothes, place, product or detail; a beat
  missing, added or in another order; another hand; another framing or camera;
- "picture" already shows what happens in the beats, or something that framing can't show. Framing "product" is the WHOLE
  product, from its top edge to its bottom edge: a "picture" that cuts it, even a close-up the seller asked for, is wrong.
  That is for the picture only: in the "video" the camera goes close, as the "move" says, and the rest leaves the frame;
- someone who talks looks or glances away from the camera;
- a hand pulls, lifts, pinches or stretches the product; the person turns around or the camera goes around;
- in a product shot both the camera and the person move, or the "move" or the "detail" isn't the shot's;
- two sentences of the same prompt contradict each other.
Not problems: the words given by their meaning in English (the models read English only, and the voice is the seller's
own recording: never ask for the original words); what the director changed in the seller's scenario because the AI
models can't film it (a price on the screen, a pull, a turn); a matter of taste or wording. "problems" is empty when the prompts are right: most are."""
_CHECK = _obj({"problems": {"type": "array", "items": _obj({"where": {"type": "string", "enum": ["picture", "video"]},
                                                          "what": _STR})}})
# what the checker must never miss: the lips need a face that looks at us
_LOOKS_AWAY = re.compile(r"\b(look|glanc|gaz|peer)\w*\s+(briefly\s+|quickly\s+)?(down|away|aside|at (his|her|their|the) "
                         r"(?!camera|lens|viewer))|\blower\w*\s+(his|her|their|the)\s+(eyes|gaze|head)", re.I)


# ---------------------------------------------------------------- the inspector of the pictures
INSPECTOR_ASK = """You are the quality checker of a video ad, before money is spent on the video. The LAST image is an AI
picture of one scene. The images before it are the seller's real product photos: that same product must appear in the
scene, exactly as it is.

Compare the product in the scene with the real one, part by part: its type, its colour, its shape and width, and every
distinctive detail (a line, a seam, a pocket, a button, a logo, a label): is each one there, at the same place, going
from the same point to the same point, on each side? Is there a detail that doesn't exist on the real one?
"details": for each distinctive detail, where it starts and ends on the real product, then in the scene.
"differences": then every difference. Not differences: the folds, the light, the angle, a part that is out of the frame
or hidden, how the product hangs because someone wears it. If the product isn't in the scene at all, there are none.
Also a fault of the picture itself that anyone would notice: a hand with a wrong number of fingers, an impossible limb,
the same person twice, letters written over the picture.
"severity": "serious" if a buyer who receives the product would say "this is not what I saw in the ad", or if anyone
would see at once that the picture is fake; else "small". When you are not sure, "small".
"fix": for the AI that will make the picture again, in English: what must be different, in one sentence ("" if nothing
is serious).
"fr", "en", "ar": the serious differences told to the seller in one short, simple sentence (under 20 words), in French,
in English and in Arabic ("" if nothing is serious)."""
_INSPECTION = _obj({
    "details": {"type": "array", "items": _obj({"detail": _STR, "on_the_real_one": _STR, "in_the_scene": _STR})},
    "differences": {"type": "array", "items": _obj({"what": _STR, "severity": {"type": "string", "enum": ["serious", "small"]}})},
    "fix": _STR, "fr": _STR, "en": _STR, "ar": _STR})
INSPECTOR_WAIT = 60          # seconds: past this the picture is shown unchecked


async def inspect(pid: str, photos: list[str], picture: str) -> dict | None:
    """What is seriously wrong in a scene's picture next to the product's photos: {"fix", "fr", "en", "ar"}, kept with
    the ad by the caller. None: nothing is, or it couldn't be checked (a picture is never held back for that)."""
    d = projects.pdir(pid)
    files = [f for f in (d / p for p in photos[:3]) if f.is_file()]
    if config.MOCK_MODE or not config.OPENROUTER_API_KEY or not config.INSPECTOR_MODEL or not files:
        return None
    try:
        got = await asyncio.wait_for(_ask(pid, "picture check", INSPECTOR_ASK, "The product's photos, then the scene.",
                                          _INSPECTION, [*files, d / picture]), INSPECTOR_WAIT)
        serious = [x["what"] for x in got.get("differences") or [] if isinstance(x, dict) and x.get("severity") == "serious"]
        log.info("picture checked ad=%s picture=%s serious=%s", pid, picture, serious)
        if not serious:
            return None
        en = str(got.get("en") or serious[0]).strip()[:300]
        return {"fix": str(got.get("fix") or "; ".join(serious)).strip()[:500], "en": en,
                **{lang: str(got.get(lang) or en).strip()[:300] for lang in ("fr", "ar")}}
    except Exception:  # noqa: BLE001
        log.warning("picture not checked ad=%s picture=%s", pid, picture, exc_info=True)
        return None


# ---------------------------------------------------------------- answers kept with the ad
def _key(kind: str, *parts) -> str:
    return f"{kind}:" + hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


async def _known(pid: str, key: str) -> dict | None:
    if key not in prompts._cache:
        saved = (await background.to_thread(prompts._saved, pid)).get(key)
        if isinstance(saved, dict) and saved:
            prompts._cache[key] = saved
    return prompts._cache.get(key)


async def _remember(pid: str, key: str, answer: dict) -> None:
    prompts._cache[key] = answer
    while len(prompts._cache) > 1000:
        prompts._cache.pop(next(iter(prompts._cache)))
    await background.to_thread(prompts._keep, pid, key, answer)


async def _ask(pid: str, role: str, system: str, data: dict | str, schema: dict, images=None) -> dict:
    """One question to one role. What it costs is written on the ad under the role's name."""
    model, reasoning, room = {
        "director": (config.DIRECTOR_MODEL, config.DIRECTOR_REASONING, config.DIRECTOR_MAX_TOKENS),
        "picture check": (config.INSPECTOR_MODEL, "low", 6000),
        "product": (config.DIRECTOR_MODEL, "low", 4000),             # it must have an eye for what sells
        "detail": (config.DIRECTOR_MODEL, "low", 3000),
    }.get(role, (config.PROMPT_LLM_MODEL, config.PROMPT_REASONING, config.PROMPT_MAX_TOKENS))
    answer, usage, rid = await llm.achat(system, data if isinstance(data, str) else json.dumps(data, ensure_ascii=False),
                                         images, max_tokens=room, model=model, schema=schema, reasoning=reasoning)
    await background.to_thread(costs.llm_call, pid, role, usage, rid, model)
    m = re.search(r"\{.*\}", answer, re.S)
    got = json.loads(m.group(0)) if m else {}
    if not isinstance(got, dict) or not got:
        raise ValueError(f"the {role}'s answer could not be read")
    return got


# ---------------------------------------------------------------- the roles at work
async def product_look(pid: str, photos: list[str]) -> dict:
    """What the product's photos show, and its strengths: asked once for the same photos (about $0.01). {} if it can't
    be told."""
    if config.MOCK_MODE or not config.OPENROUTER_API_KEY:
        return {}
    files = [f for f in (projects.pdir(pid) / p for p in photos[:3]) if f.is_file()]
    if not files:
        return {}
    marks = [hashlib.sha1(await background.to_thread(f.read_bytes)).hexdigest() for f in files]
    key = _key("product", PRODUCT_LOOK_ASK, marks)
    if not (seen := await _known(pid, key)):
        try:
            seen = await _ask(pid, "product", PRODUCT_LOOK_ASK, "The product's photos.", _PRODUCT, files)
            if not seen.get("what") or seen.get("worn_on") not in WORN_ON:
                raise ValueError("the product could not be described")
            await _remember(pid, key, seen)
        except Exception:  # noqa: BLE001  (the seller's words are then all there is)
            log.warning("product photos not described ad=%s", pid, exc_info=True)
            return {}
    return seen


async def strengths(pid: str, photos: list[str]) -> list[str]:
    """What is worth showing of the product, for Copilot's scenarios. [] if it can't be told."""
    async with _one_at_a_time(pid):                # the photos may be looked at already (they are, as soon as they arrive)
        seen = await product_look(pid, photos)
    return [x["what"] for x in seen.get("strengths") or [] if isinstance(x, dict) and x.get("what")][:3]


FIND_ASK = """You find one detail of a product in a picture, for a camera that will move close to it. Give positions as
fractions of the picture: x from 0 (left) to 1 (right), y from 0 (top) to 1 (bottom). If the detail is there twice (left
and right), choose the side where it is seen best and stay on it. "begin" is where the detail begins, "end" where it
ends; the same point twice for something small. "seen": false if it can't really be seen in this picture."""
_FIND = _obj({"seen": {"type": "boolean"}, **{k: {"type": "number"} for k in ("begin_x", "begin_y", "end_x", "end_y")}})


async def find_detail(pid: str, picture: str, detail: dict) -> dict | None:
    """Where the shot's detail begins and ends in its picture: {"begin": (x, y), "end": (x, y)}. Asked once for the same
    picture, so a video interrupted is asked for again with the same two images. None: not seen, or it couldn't be told."""
    key = _key("detail", FIND_ASK, picture, detail)
    if not (got := await _known(pid, key)):
        try:
            got = await _ask(pid, "detail", FIND_ASK, {"the detail": detail}, _FIND, [projects.pdir(pid) / picture])
            await _remember(pid, key, got)
        except Exception:  # noqa: BLE001
            log.warning("detail not found ad=%s picture=%s", pid, picture, exc_info=True)
            return None
    at = [got.get(k) for k in ("begin_x", "begin_y", "end_x", "end_y")]
    if not got.get("seen") or not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in at):
        return None
    return {"begin": (at[0], at[1]), "end": (at[2], at[3])}


_BRIEF = ("kind", "said", "action", "pose", "detail", "spot", "mood", "note", "who", "wearing", "place", "product",
          "seconds", "position", "framing", "camera", "starts_from", "brand")


def _brief(s: dict) -> dict:
    """What the director reads about one scene: only what is filled in."""
    moves = [prompts.CHIPS[c] for c in s.get("chips") or [] if c in prompts.CHIPS]
    out = {k: s[k] for k in _BRIEF if s.get(k)}
    return {**out, **{k: s[k] for k in ("place_seen", "product_seen") if s.get(k)}, **({"moves": moves} if moves else {})}


def _clean_shot(s: dict, shot: dict) -> dict | None:
    """The director's shot, with what the seller chose by hand and what our models can film. None: not usable."""
    kind = s.get("kind") or "broll"
    if not isinstance(shot, dict) or not isinstance(shot.get("start"), dict) or not shot.get("beats"):
        return None
    framing = s.get("framing") or prompts.framing_for(kind, shot.get("framing") or "")
    shot = {**shot, "framing": framing if framing in FRAMINGS[kind] else "medium",
            "camera": s.get("camera") or prompts.camera_for(kind, shot.get("camera") or "static"),
            "beats": [b for b in shot["beats"] if isinstance(b, dict)][:4], "person": shot.get("person") is not False}
    shot.pop("scene", None)
    what = shot.get("detail") if isinstance(shot.get("detail"), dict) else {}
    if kind != "broll" or shot.get("move") not in ("action", *GLIDES):
        shot["move"] = "none"
    if shot["move"] in GLIDES:
        if not str(what.get("what") or "").strip() or s.get("camera") or s.get("framing"):
            shot["move"] = "none"                      # nothing to glide along, or the seller chose how it is filmed
        else:
            shot.update(framing="product", camera="static")
    return shot


_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()      # gone when nobody waits


def _one_at_a_time(what: str) -> asyncio.Lock:
    """Several scenes are made at the same time, and the crew may be at work already (prepare): whoever comes second
    waits for the same answer instead of paying for it again."""
    return _locks.get(what) or _locks.setdefault(what, asyncio.Lock())


async def shot_list(pid: str, scenes: list[dict]) -> list[dict | None]:
    """The whole ad's shots, in the scenes' order. One question to the director for the scenes that are new or have
    changed; the others are locked."""
    async with _one_at_a_time(pid):
        seen: dict = {}
        for s in scenes:                              # each place and each product is looked at once
            s["place_seen"] = await prompts.place_look(pid, s.get("place_image") or "", s.get("place_from"))
            photos = tuple(s.get("product_images") or [])
            if photos not in seen:
                seen[photos] = await product_look(pid, list(photos))
            s["product_seen"] = seen[photos]
        keys = [_key("shot", DIRECTOR_ASK, _brief(s)) for s in scenes]
        shots = [await _known(pid, k) for k in keys]
        if not all(shots):
            ad = {k: scenes[0][k] for k in ("ad_kind", "story", "brand") if scenes and scenes[0].get(k)}
            kept = next((x["character"] for x in shots if x and x.get("character")), "")        # one character an ad
            ad.update({"character": kept} if kept else {})
            ask = {"ad": ad, "scenes": [{"scene": j + 1, **_brief(s), **({"follows": j} if s.get("follows") else {}),
                                         **({"locked": shots[j]} if shots[j] else {})} for j, s in enumerate(scenes)]}
            got = await _ask(pid, "director", DIRECTOR_ASK, ask, _SHOTS)
            made = {x.get("scene"): x for x in got.get("shots") or [] if isinstance(x, dict)}
            for j, s in enumerate(scenes):
                if not shots[j] and (shot := _clean_shot(s, made.get(j + 1) or {})):
                    shots[j] = shot = {"character": kept or str(got.get("character") or "").strip(), **shot}
                    await _remember(pid, keys[j], shot)
    return shots


# the voice is the seller's recording and the models read English: a remark about the language is never a problem
_LANGUAGE = re.compile(r"\b(tunisian|derja|arabic|french|english)\b", re.I)


def _problems(kind: str, got: dict, found: list) -> list[str]:
    out = [f"{x['where']}: {x['what']}" for x in found
           if isinstance(x, dict) and x.get("what") and x.get("where") and not _LANGUAGE.search(x["what"])][:6]
    for m in _LOOKS_AWAY.finditer(got["video"]) if kind == "talking" else ():
        if not re.search(r"\b(never|not|without|no)\b[^.]{0,25}$", got["video"][:m.start()], re.I):
            out.append(f'video: "{m.group(0)}": the eyes must stay on the camera the whole time.')
            break
    return out


async def _film(pid: str, s: dict, shot: dict) -> dict:
    """The cameraman's two prompts for one shot, read by the checker and sent back once if something is wrong."""
    kind = s.get("kind") or "broll"
    facts = {k: s[k] for k in ("who", "wearing", "place", "place_seen", "spot", "product", "product_seen") if s.get(k)}
    job = {"kind": kind, "facts": facts, "shot": shot, **{k: v for k, v in _brief(s).items() if k == "moves"}}
    key = _key("film", CAMERAMAN_ASK, CHECKER_ASK, job)
    if known := await _known(pid, key):
        return known

    async def write(more: dict | None = None) -> dict:
        got = await _ask(pid, "cameraman", CAMERAMAN_ASK, {**job, **(more or {})}, _PROMPTS)
        if not (str(got.get("picture") or "").strip() and str(got.get("video") or "").strip()):
            raise ValueError("the cameraman's answer is not whole")
        return {k: str(got[k]).strip() for k in ("picture", "video")}

    got = await write()
    asked = {k: s[k] for k in ("said", "action", "pose", "detail", "spot", "mood", "note") if s.get(k)}
    try:
        found = (await _ask(pid, "checker", CHECKER_ASK, {"asked": asked, **job, **got}, _CHECK)).get("problems") or []
    except Exception:  # noqa: BLE001  (an unread prompt is still a good prompt: what code checks stays)
        log.warning("prompts not checked ad=%s", pid, exc_info=True)
        found = []
    if problems := _problems(kind, got, found):
        log.info("prompts sent back ad=%s problems=%s", pid, problems)
        try:
            got = await write({"before": got, "fix": problems})
        except Exception:  # noqa: BLE001
            log.warning("prompts not corrected ad=%s: the first ones are used", pid, exc_info=True)
    await _remember(pid, key, got)
    return got


async def direct(pid: str, sid: str, scenes: list[dict]) -> dict:
    """Scene `sid`'s inputs (prompts.gather) with the crew's prompts for it: "picture", "video", "framing", "camera",
    "worn", "person". `scenes`: every scene of the ad, in order. As typed in test mode, or if a role fails."""
    j = next(k for k, s in enumerate(scenes) if s["id"] == sid)
    out = {**scenes[j], "light": prompts.light_for(scenes[j].get("place", ""))}
    if config.MOCK_MODE or not config.OPENROUTER_API_KEY or not any(_brief(scenes[j]).get(k) for k in prompts._FREE):
        return out
    try:
        shot = (await shot_list(pid, scenes))[j]
        if not shot:
            raise ValueError("the director left this scene out")
        async with _one_at_a_time(f"{pid}/{sid}"):
            got = await _film(pid, scenes[j], shot)
    except Exception:  # noqa: BLE001
        log.warning("scene not directed by the crew ad=%s scene=%s: sent as typed", pid, sid, exc_info=True)
        return out
    worn = (scenes[j].get("product_seen") or {}).get("worn_on")
    return {**out, **got, "place_seen": scenes[j].get("place_seen") or "", "framing": shot["framing"], "camera": shot["camera"],
            "person": "yes" if shot["person"] else "no", "move": shot.get("move") or "none", "detail": shot.get("detail") or {}, **({"worn": "no" if worn == "not worn" else "yes"} if worn else {})}


async def scenes_of(pid: str) -> list[dict]:
    """What every scene's layers say, read from the timeline as it is now, with what the brand says of itself."""
    from ..repositories import brands
    from . import actors
    t = await background.to_thread(projects.load_timeline, pid)
    card = await background.to_thread(brands.get, t["ad"]["brand_id"]) if (t.get("ad") or {}).get("brand_id") else None
    return await background.to_thread(prompts.gather_all, t, actors.describe, (card or {}).get("description") or "")


async def prepare(pid: str) -> None:
    """The crew's work ahead of the first picture, while the seller reads Copilot's answer: the whole shot list, and
    the first picture's prompts. The picture then starts at once."""
    from . import credits
    try:
        scenes = await scenes_of(pid)
        if scenes:
            first = credits.anchor((await background.to_thread(projects.load, pid))["script"]["scenes"])
            await direct(pid, scenes[first]["id"], scenes)
    except Exception:  # noqa: BLE001  (only a head start: the picture asks again)
        log.warning("crew not prepared ad=%s", pid, exc_info=True)
