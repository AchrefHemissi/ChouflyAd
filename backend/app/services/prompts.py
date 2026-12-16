"""The prompts sent to the image and video models. Server-side only: never sent to the browser.

In an ad's script, an empty actor_prompt / image_prompt / motion_prompt means "use our default".
motion_prompt is the camera motion of a product shot, and what the actor does in a talking scene.
The person can still type their own text in the advanced editor; it then replaces the default
part, and the quality instructions below are always added around it.
"""

# --- defaults for an empty field ---------------------------------------------------------------
ACTOR = ("Photorealistic young Tunisian man, 25, athletic build, short dark hair, light beard, "
         "friendly confident expression, natural skin, shot on iPhone, natural daylight")

SCENE = {
    "talking": "The same person wearing the product from the photos, sunny street in Tunis, "
               "natural light, medium shot from the waist up so the hands are visible, looking at the camera",
    # a product that isn't worn (a perfume, a phone, a dish: #77): it is in their hands
    "talking_held": "The same person holding the product from the photos, sunny street in Tunis, "
                    "natural light, medium shot from the waist up so the hands and the product are visible, looking at the camera",
    # used only when a product shot has no instruction of its own (the planner writes one for each: jobs.ensure_direction)
    "broll": "Close-up of the main detail of the product from the photos, the camera at the product's height",
}

# How the actor acts in a talking scene (OmniHuman v1.5 follows a short English direction).
# The face and lips already follow the voice; this gives the body something to do that fits the line.
ACTING = {
    "first": "The person grabs attention: lifts their eyebrows, smiles, leans slightly toward the camera "
             "and opens a hand as if telling a friend something new",
    "middle": "The person explains with natural hand gestures, points to the clothes they are wearing, "
              "nods when stressing a word",
    "last": "The person invites the viewer to buy: points at the camera with a confident smile, then a small nod",
}
ACTING_HELD = {**ACTING, "middle": "The person explains with natural hand gestures, shows the product in their hand to "
                                   "the camera, nods when stressing a word"}

MOTION = {
    "broll": "slow cinematic push-in on the product, the person moves slightly and naturally, "
             "light and background stay the same",
}
MOTION_FALLBACK = "slow cinematic camera push-in"

# --- quality instructions, always added ---------------------------------------------------------
# what keeps a face from looking "AI": real skin, no retouching, a phone photo, not a studio render
_REAL_SKIN = ("natural skin texture with visible pores and small imperfections, no retouching, no beauty filter, "
              "not airbrushed, candid phone photo")
_ACTOR_STYLE = f", vertical portrait photo, plain background, looking at camera, photorealistic, {_REAL_SKIN}"
_SAME_PERSON = "The person must be exactly the same person as in the first reference image. "
_SAME_PRODUCT = ("Any clothing or product shown must match the product reference images exactly "
                 "(same cut, colour, seams, piping and details). Photorealistic, vertical 9:16 phone photo, "
                 f"{_REAL_SKIN}, no text, no logos.")
# a product that isn't worn (#77): its shape, label and size, held or used the way it really is
_SAME_PRODUCT_HELD = ("The product shown must match the product reference images exactly (same shape, colour, "
                      "material, label and details), at its true size in the person's hands or in the place, held or "
                      "used the way people really use it; the person never wears it. Photorealistic, vertical 9:16 "
                      f"phone photo, {_REAL_SKIN}, no text, no logos.")
_MOTION_STYLE = (", photorealistic, smooth motion, keep the clothes and the product exactly as in the image, "
                 "nobody talks on screen (the voice is added later)")
# the framing a scenario block asks for, in the words the image model understands
SHOT = {"medium": "medium shot from the waist up, hands visible",
        "full": "full body shot from head to shoes",
        "knees": "shot from the knees up, the face and the trousers both clearly visible",
        "seated": "the person sitting, the shoes toward the camera, the face and the shoes both clearly visible",
        "close": "close-up shot"}
# The lip-sync models draw the mouth from the picture's pixels: seen full body, the face was 70 px wide and blurred
# (it goes first: at the end of a long prompt the picture model ignored it and filmed from the knees up)
_FACE = ("Tight portrait framing, the camera about one metre from the person: the picture is cropped at the waist, the "
         "head is in the upper third and the face is large and sharp, about a third of the picture's width, both eyes "
         "and the mouth clearly visible, the eyes looking straight into the camera. Legs, feet and the floor are "
         "outside the picture. ")
# trousers, a skirt, shoes: what is sold is seen while they talk, the face as big as that allows
_FACE_KNEES = ("Framing from the knees up, the camera about two metres from the person, at the height of their chest: the "
               "top of the head is close to the top edge and the knees are at the bottom edge, so the person fills the "
               "whole height of the picture. The face is sharp, both eyes and the mouth clearly visible, the eyes "
               "looking straight into the camera, and what they wear on the legs is clearly visible, well lit, nothing "
               "in front of it. The feet are outside the picture. ")
_FACE_SEATED = ("The person sits on a low step or ledge of the place, leaning toward the camera, one foot forward toward "
                "it, so the face and the shoes are both large and sharp in the same picture: the camera is low and "
                "close, the person fills the picture from the top edge to the bottom edge. Both eyes and the mouth are "
                "clearly visible, the eyes looking straight into the camera. ")
_FACES = {"knees": _FACE_KNEES, "seated": _FACE_SEATED}
TALKING = ("close", "medium", "knees", "seated")        # how someone talking may be filmed


def camera_for(kind: str, camera: str) -> str:
    """A product shot is never an orbit, whoever asked for it (#88): the video model only has one picture, and it
    invented the side and the back of the trousers."""
    return "slow push-in" if kind == "broll" and camera == "slow orbit" else camera


def framing_for(kind: str, framing: str) -> str:
    """A talking scene is never full body, whoever asked for it (#88): its face would be too small for the lips. From
    the knees up shows the clothes and keeps the face readable."""
    if kind == "broll":
        return "full" if framing in ("knees", "seated") else framing
    return "knees" if framing == "full" else framing


# camera moves the video models know well (Higgsfield's guides describe the shot the same way); phase 2 picks one
CAMERAS = ("static", "slow push-in", "slow pull-out", "slow orbit", "slow pan", "handheld", "tracking")
_SAME_PLACE = ("Keep the same place, light and time of day as the last reference image, filmed from the angle this "
               "shot needs (never that image pasted behind the person), and the person wears exactly the same "
               "clothes as in that image, so this shot belongs to the same video. ")
_ACTING_STYLE = (". Expressive face that matches the tone of their voice, natural head and shoulder movement, "
                 "never frozen, keeps eye contact with the camera, stable camera, realistic. The hands never pull or "
                 "stretch the clothes or the product: they keep exactly the shape they have in the image.")


def sheet_text(script: dict, place: str = "") -> str:
    """The ad's character and place sheet, pasted unchanged at the start of every image and video prompt
    (the way Higgsfield keeps a character consistent): who, what they wear, where, which light."""
    sh = (script or {}).get("sheet") or {}
    who = actor(script or {}).split(",")[0:3]
    parts = [f"Character: {', '.join(x.strip() for x in who)}"]
    for key, label in (("wardrobe", "Wearing"), ("place", "Place"), ("light", "Light")):
        v = ((place if key == "place" and place else sh.get(key)) or "").strip().rstrip(".")   # the scene's own place first
        if v:
            parts.append(f"{label}: {v}")
    return ". ".join(parts) + ". "


PLACE = "a sunny street in Tunis with white walls and blue doors"


def place_text(script: dict, description: str = "") -> str:
    """Where the ad is filmed: what the person typed, else the scenario's sheet, else our default."""
    return (description or ((script or {}).get("sheet") or {}).get("place") or PLACE).strip().rstrip(".")


def place_image(script: dict, description: str = "") -> str:
    """Prompt for the place on its own (no one in it): every scene picture is then made in it."""
    light = (((script or {}).get("sheet") or {}).get("light") or "natural daylight").strip().rstrip(".")
    return (f"An empty location, no people: {place_text(script, description)}. {light}. Vertical 9:16 phone photo "
            "at eye level, photorealistic, real textures, a clear spot in the middle where a person could stand, "
            "nothing blurry, no text, no logos.")


def actor_from_photo() -> str:
    """A real person's photo -> a clean actor portrait of that same person."""
    return ("The exact same real person as in the reference photo: same face, identity, age, skin tone, hair and "
            "beard, nothing beautified. A vertical 9:16 portrait photo of them standing, from the chest up, facing the "
            "camera with a relaxed friendly expression, hands visible, plain light background, soft daylight, "
            f"wearing a plain t-shirt, {_REAL_SKIN}.")


def actor(script: dict) -> str:
    return (script.get("actor_prompt") or "").strip() or ACTOR


def actor_image(script: dict) -> str:
    """Prompt for the actor portrait."""
    return actor(script) + _ACTOR_STYLE


# A place picture used "as it is" comes out as a flat backdrop behind a pasted-in person, which looks fake: it only
# shows what the place looks like, and the shot is filmed there for real.
_IN_PLACE = ("The last reference image only shows what the place looks like: film the scene there for real, as a "
             "frame of a video shot on location. Rebuild the place around the person from this shot's own camera "
             "height and angle, with real depth and perspective, the person really in it (the "
             "place's light and shadows on them). Keep its kind of place, style, colours and light; small details can "
             "differ. Never use that image as a flat backdrop behind the person. ")
_FOLLOWS = ("This shot comes right after the last reference image, a frame of the video: the same moment, the same "
            "person, clothes, place and light, now framed on the product. ")
_FOLLOWS_ALONE = ("This shot comes right after the last reference image, a frame of the video: the same place and light, "
                  "now framed on the product alone, with nobody in the frame. ")
_CLOSE_ALONE = ("It is filmed for real in the place the last reference image shows (that image only shows what the place "
                "looks like, never paste it behind the product): only a small, nearby part of that place shows around "
                "the product, at its true scale, softly out of focus. Nobody is in the frame. ")
# A product shot is taken close to the product. Told "the same background", the image models paste the whole wide
# place behind a close-up and the person looks like a giant: say what a real camera this close would see instead.
_PRODUCT_FRAME = "The product fills most of the frame and the face is out of the frame. "
_CLOSE_PLACE = ("It is filmed for real in the place the last reference image shows (that image only shows what the "
                "place looks like, never paste it behind the product), seen the way a real camera this close sees it: "
                "only a small, nearby part of that place shows behind the product (a bit of wall, floor or doorway), "
                "at its true scale, softly out of focus. Never the whole place shrunk behind the person: the person "
                "keeps their real size. ")
_CLOSE_SCALE = ("The background is only the small part of the place a camera this close would see, at its true scale, "
                "softly out of focus. ")


def scene_image(scene: dict, has_actor: bool, has_place: bool = False, sheet: str = "", follows: bool = False,
                in_place: bool = False, worn: bool = True, person: bool = True) -> str:
    """Prompt for a scene still: the sheet + what we see + same person + same product (+ same place as scene 1).
    worn=False: a product people don't wear (#77): held or used, never worn. person=False: a product shot with
    nobody in it (#88): the rules about the person would contradict it."""
    talking = SCENE["talking"] if worn else SCENE["talking_held"]
    same_product = _SAME_PRODUCT if worn else _SAME_PRODUCT_HELD
    what = (scene.get("image_prompt") or "").strip() or (talking if scene.get("type") != "broll" else SCENE["broll"])
    setting = (scene.get("setting") or "").strip().rstrip(".")
    if setting:
        what = f"{what.rstrip('. ')}, {setting}"
    shot = SHOT.get(framing_for(scene.get("type") or "", scene.get("shot") or ""))
    if shot:
        what = f"{what.rstrip('. ')}, {shot}"
    if scene.get("type") == "broll" and not person:
        place = (_FOLLOWS_ALONE + _CLOSE_SCALE) if follows else _CLOSE_ALONE if (in_place or has_place) else _CLOSE_SCALE
        return sheet + f"{what}. The product fills most of the frame. " + place + same_product
    if scene.get("type") == "broll":            # close to the product: the framing and the true scale of the place
        place = (_FOLLOWS + _CLOSE_SCALE) if follows else _CLOSE_PLACE if (in_place or has_place) else _CLOSE_SCALE
        return sheet + f"{what}. " + _PRODUCT_FRAME + (_SAME_PERSON if has_actor else "") + place + same_product
    return (_FACES.get(framing_for("talking", scene.get("shot") or ""), _FACE) + sheet + f"{what}. " + (_SAME_PERSON if has_actor else "")
            + (_FOLLOWS if follows else _IN_PLACE if in_place else _SAME_PLACE if has_place else "")
            + same_product)


def acting(scene: dict, position: str, sheet: str = "", worn: bool = True) -> str:
    """Direction for a talking clip. position: "first", "middle" or "last" talking scene of the ad.
    In a talking scene, the advanced editor's "what he does" field (motion_prompt) replaces the default."""
    acts = ACTING if worn else ACTING_HELD
    what = (scene.get("motion_prompt") or "").strip() or acts.get(position, acts["middle"])
    # the models can't read Derja: say in English what is said and how, so the gestures fit the words
    meaning = (scene.get("meaning") or "").strip().strip('"')
    tone = (scene.get("emotion") or "").strip().rstrip(".")
    said = f'The person says to the camera: "{meaning}". ' if meaning else ""
    feel = f"Tone: {tone}. " if tone else ""
    style = _ACTING_STYLE
    cam = (scene.get("camera") or "").strip()
    if cam and cam != "static":
        style = style.replace("stable camera", f"camera: {cam}")
    return sheet + said + feel + what.rstrip(". ") + style


def scene_motion(scene: dict, sheet: str = "") -> str:
    """Prompt for a product-shot clip: the sheet + how the camera and subject move."""
    how = (scene.get("motion_prompt") or "").strip() or MOTION.get(scene.get("type"), MOTION_FALLBACK)
    cam = (scene.get("camera") or "").strip()
    if cam and cam.lower() not in how.lower():
        how = f"Camera: {cam}. {how}"
    return sheet + how + _MOTION_STYLE


# The sound of each kind of place, for ElevenLabs sound effects (one loop per kind, kept for every ad).
AMBIENCE = {
    "street": "Calm daytime street ambience in a Mediterranean city: distant traffic, footsteps, faint voices, a few birds. No music, no speech up close.",
    "market": "Busy outdoor market ambience in a North African medina: crowd murmur, distant vendors calling, footsteps. No music.",
    "shop": "Quiet clothing boutique ambience: soft room tone, hangers clicking, distant footsteps, a door far away. No music.",
    "cafe": "Café terrace ambience: cups and saucers, low chatter, a coffee machine in the distance. No music.",
    "gym": "Gym ambience: weights clanking softly, a treadmill hum, distant voices. No music.",
    "home": "Quiet apartment room tone: faint street outside the window, a clock far away. No music.",
    "beach": "Beach ambience: gentle waves, light wind, distant seagulls and people. No music.",
}


# =============================================================================================================
# The prompt builder (#49): a scene's prompts are written from its own layers at the moment a picture or video
# is made, and never stored (decision 009). Five steps:
#   1. the scene's inputs, as the seller typed them (gather): chips are codes with a tested English sentence;
#   2. a cheap text AI directs the scene (direct, #84): it reads the scene, the ad and the scenes around it, and
#      writes the picture's first moment and what happens in the video, in English; chips need no AI;
#   3. conflicts settled by fixed rules: the scene's own layers, then the ad's story, then our defaults;
#   4. fixed slots per model, with our rules added by code whatever the AI wrote (picture, acting, motion): the
#      scene's own actor and place, the product as in its photos, the seller's framing, camera and moves;
#   5. each slot kept short enough for the models (MAX_SLOT), so the rules at the end are never cut.
# =============================================================================================================
import hashlib as _hashlib
import json as _json
import logging as _logging
import re as _re

_log = _logging.getLogger("choufly.prompts")

# Action chips: a code in the ad, a tested English sentence here (no AI needed, the same words every time).
CHIPS = {
    "shows_fabric": "lightly runs a flat hand over the fabric to show its texture",
    "points_product": "points at the product",
    "turns_around": "turns slowly to show the whole outfit",
    "walks_to_camera": "walks a few steps toward the camera",
    "smiles": "smiles warmly at the camera",
    "thumbs_up": "gives a confident thumbs up",
    "points_camera": "points at the camera with a confident smile",
    "holds_up": "holds the product up next to their face",
}

# The longest each free-text slot may be in a prompt (characters). The models read long prompts badly, and our
# rules come last: capping the slots keeps them whole. Nano Banana takes long prompts; OmniHuman and Kling less.
MAX_SLOT = {"who": 200, "wearing": 250, "place": 250, "spot": 150, "light": 100, "pose": 500, "detail": 400,
            "action": 400, "mood": 60, "said": 400, "story": 300, "product": 200, "picture": 1400, "video": 1500}
_PLACE_LIGHT = {"outdoor": "natural daylight", "indoor": "soft indoor light"}
_OUTSIDE = _re.compile(r"\b(street|road|beach|park|terrace|medina|market|garden|outside|outdoor|rue|plage|souk|"
                       r"شارع|بحر|سوق)\b", _re.I)


def _cut(text: str, n: int) -> str:
    text = _re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def light_for(place: str) -> str:
    """The light, picked from the place (the planner's separate "light" is gone): daylight outside, soft inside."""
    return _PLACE_LIGHT["outdoor" if _OUTSIDE.search(place or "") else "indoor"] if place else _PLACE_LIGHT["outdoor"]


def sheet(who: str, wearing: str = "", place: str = "", light: str = "", product: str = "") -> str:
    """One scene's character and place sheet, at the start of its prompts: who, what they wear, where, which light,
    and what the ad sells (#77: the models know a perfume from a hoodie). Built from the scene's own Actor and Place
    layers (a scene played by another actor gets that actor)."""
    parts = [f"Character: {_cut(who or ACTOR, MAX_SLOT['who']).rstrip('.')}"]
    for label, v, key in (("Wearing", wearing, "wearing"), ("Place", place, "place"), ("Light", light, "light"),
                          ("Product", product, "product")):
        v = _cut(v, MAX_SLOT[key]).rstrip(".")
        if v:
            parts.append(f"{label}: {v}")
    return ". ".join(parts) + ". "


def gather(t: dict, sid: str, who_of=None) -> dict:
    """Step 1: what one scene's layers say, as the seller typed it, with the fallbacks settled.
    `who_of(cast_actor)` describes a library actor (services/actors.describe); `t` is the timeline."""
    from . import timeline
    s = timeline.scene(t, sid)
    L = s.get("layers") or {}
    cast = t.get("cast") or {}
    actor, place = L.get("actor") or {}, L.get("place") or {}
    act, prod = L.get("action") or {}, L.get("product") or {}
    a = next((x for x in cast.get("actors") or [] if x["id"] == (actor.get("actor") or "a1")), None) or {}
    who = (a.get("description") or "").strip() if a.get("id") == "a1" else ""
    if not who and who_of and a.get("from_actor"):
        who = who_of(a) or ""
    pl = next((x for x in cast.get("places") or [] if x["id"] == place.get("place")), None) \
        or ((cast.get("places") or [None])[0] if place.get("place") is None else None) or {}
    talking = [x["id"] for x in t["scenes"] if x.get("kind") == "talking"]
    position = "first" if len(talking) > 1 and sid == talking[0] else "last" if talking and sid == talking[-1] else "middle"
    j = timeline.index(t, sid)
    return {
        "ad_kind": (t.get("ad") or {}).get("format") or "auto", "scene": f"{j + 1} of {len(t['scenes'])}",
        "seconds": s.get("secs") or 3,
        "before": _around(t["scenes"][j - 1]) if j > 0 else {},
        "after": _around(t["scenes"][j + 1]) if j + 1 < len(t["scenes"]) else {},
        "kind": s.get("kind", "broll"),
        "framing": framing_for(s.get("kind", "broll"), (s.get("shot") or {}).get("framing", "")),
        "camera": camera_for(s.get("kind", "broll"), (s.get("shot") or {}).get("camera", "")), "position": position,
        "who": who, "wearing": actor.get("wearing", ""), "place": (pl.get("description") or "").strip(),
        "place_image": pl.get("image") or "", "place_from": pl.get("from_place"),   # described (place_look)
        "spot": place.get("spot", ""), "pose": act.get("pose", ""), "action": act.get("text", ""),
        "chips": [c for c in act.get("chips") or [] if c in CHIPS], "mood": act.get("mood", ""),
        "detail": prod.get("detail", ""), "photos": prod.get("photos") or [], "note": act.get("note", ""),
        "said": (L.get("speech") or {}).get("text", ""), "story": ((t.get("ad") or {}).get("story") or "").strip(),
        "product": ((t.get("ad") or {}).get("info") or "").strip(),       # "What is this ad for?" (#77)
    }


def _around(s: dict) -> dict:
    """A scene next to the one being directed, in short: so the AI makes them follow on (#84)."""
    L = s.get("layers") or {}
    out = {"kind": s.get("kind", "broll"), "said": _cut((L.get("speech") or {}).get("text"), 200),
           "action": _cut((L.get("action") or {}).get("text"), 200)}
    return {k: v for k, v in out.items() if v}


# Things people wear or carry on them (#77): when the AI can't say, these words in the product's description do.
_WORN = _re.compile(r"\b(cloth\w*|shirt|t-?shirt|tee|hoodie|sweat\w*|jeans?|baggy|pants?|trousers?|dress\w*|robe|skirt|"
                    r"jupe|jacket|veste|coat|manteau|shoes?|sneakers?|baskets?|chaussures?|boots?|bags?|sacs?|hats?|caps?|"
                    r"casquette|scarf|hijab|jewel\w*|bijoux?|rings?|bague|necklace|collier|bracelet|watch|montre|"
                    r"glasses|lunettes|socks?|chaussettes?|abaya|jebba|kachabia|pyjamas?|outfit|tenue|wear\w*|"
                    r"qmach|sabbat|7wayej|hwayej|ملابس|حوايج|سباط|صباط)\b", _re.I)


def is_worn(en: dict) -> bool:
    """Whether the ad's product is worn (clothes, shoes, a bag, jewellery): what the prompt AI said, else its words.
    An ad that doesn't say what it is for stays as it always was (the app began with clothes)."""
    v = str(en.get("worn") or "").strip().lower()
    if v in ("yes", "no"):
        return v == "yes"
    product = (en.get("product") or "").strip()
    return not product or bool(_WORN.search(product))


_FREE = ("who", "wearing", "place", "spot", "pose", "detail", "action", "mood", "said", "story", "note", "product")
_CONTEXT = ("ad_kind", "scene", "seconds", "position")          # the ad around the scene: always sent
DIRECT_ASK = """You are the director of one scene of a short vertical (9:16) video ad that a Tunisian seller makes
with AI image and video models, and you write the two prompts those models get for it. You get a JSON object: the
scene as the seller filled its form, in any language (Tunisian Derja in Arabic or Latin letters, French, Arabic,
English), and the ad around it:
- "kind": "talking" (a person speaks to the camera; their voice and lips come from the seller's recording) or
  "broll" (a shot of the product, a place or anything else; nobody speaks on screen).
- "said": what the person says out loud. "action": the scene's scenario. "pose" (talking) or "detail" (broll): what
  the seller wants the first moment to show. "spot": where in the place. "mood": the tone. "note": what the seller
  asked for this scene beyond the rest: it wins over your own ideas, never over a fact typed elsewhere.
- "who" (the scene's actor), "wearing", "place" (the scene's place, as the seller named it), "place_seen" (what
  the place's photo really shows: trust it over "place"), "product" (what the ad sells and how people use it),
  "story" (the ad's idea). "framing" and "camera", when given, were chosen by the seller: follow them.
- "ad_kind" (try_on, review, unboxing, offer or auto), "scene" (e.g. "2 of 5"), "seconds" (its length),
  "position" (first, middle or last talking scene), "before" and "after" (the scenes next to it, in short).

First understand the scene: what is said and with what feeling (excited, convincing, calm, funny, surprised...),
what it does in the ad (the first one grabs attention, the last one invites to buy), how it follows the scene
before and leads to the next. Then return ONLY a JSON object, in clear English:

"picture": the prompt of the image model, which makes the scene's first moment as a photo. It also gets reference
  images: the scene's actor, the product photos and the scene's place. Write one flowing, concrete paragraph of
  80-150 words, in this order: who (as "who" and "wearing" say, nothing more), where (the place and the spot),
  what this first moment shows (the expression, where the eyes look, the pose, where each hand is, the product; for "broll": the
  product or detail that fills the frame, what is sharp), the framing and the camera's height and angle, the light
  that fits the place, and the look: a candid, photorealistic vertical phone photo.
"video": the prompt of the video model, which starts from that photo.
  For "talking" (a lip-sync model that gets the photo and the voice; the lips follow the voice): 110-170 words of
  precise acting direction, as a director tells an actor. Start with what the person says (its meaning, in English,
  in quotes) and the tone. Then cut the sentence into 2 to 4 beats and direct each one, in order: 'On "look at
  this bag": ...'. Every beat says, concretely:
    - the eyes: on the camera, the WHOLE time, also while pointing (never write that they look or glance elsewhere);
    - the hands: which hand does what, where it starts and exactly where it goes ("the right hand rises
      from the hip and points at the buckle of the bag on the left shoulder"), and what the other hand does meanwhile;
    - the body and head: a step, a lean, a tilt, a nod, on which word;
    - the face: the eyebrows, the smile, the energy.
  The gestures show what the words are about: a word about the product goes with a gesture toward that very part of
  it. Gestures are BIG enough to be seen on a phone: the hand starts away from the product (in "picture" it hangs at
  the side or is raised at chest height), makes a clear move of the whole forearm, and the pointing finger is well
  visible. A hand that is already on the product, or only slides on it, looks like nothing happens. One gesture a
  beat, finished before the next, at a natural pace. End on the last pose, held.
  For "broll" (a video model, no sound): 50-90 words. ONE thing moves, as in a real film:
    - either the camera moves ("slow push-in", "slow pan") and the person stands still, only breathing: the whole
      picture comes closer together, the product and the background alike. The move is small: write that at the end
      the WHOLE product is still in the frame, from its top to its bottom, never a tight shot of the fabric;
    - or the camera is "static" and the person does one everyday action where they are (takes two steps toward the
      camera, slides a hand in the pocket): the background doesn't move at all.
  Say which one, what exactly moves, from where to where, and that the rest stays still. Never a person who turns or
  slides on the spot like on a turntable.
"person": "yes" if any part of a person is seen in "picture" (a hand or the legs count), else "no".
"framing": for "talking": "medium" (waist up), "close" (face and shoulders), "knees" (from the knees up) or "seated"
  (sitting, the shoes toward the camera). For "broll": "medium", "full" (head to shoes) or "close" (a detail).
"camera": one of "static", "slow push-in", "slow pull-out", "slow orbit", "slow pan", "handheld", "tracking".
When there is a "product": "worn": "yes" if people wear or carry it on them (clothes, shoes, bags, jewellery,
  glasses, watches), else "no".

Rules:
- Everything the scenario ("action"), the "pose" or "detail" and the "note" ask for happens, in its order: if the
  seller says she smells the perfume, she smells it. Keep every idea and detail the seller gave and never
  contradict it; your own ideas only fill what they left open.
- Describe the person only with what "who" and "wearing" say, never more: no other face, hair, age, body or
  clothes; the place only with what "place_seen" and "place" say (its photo is given to the model). Never change who is in the
  scene, what they wear or where it happens.
- Every scene happens in its own "place", product shots too (a close shot shows only a small nearby part of it).
  Words like "clean background", "studio" or "plain backdrop" mean a tidy, simple spot in that place, never a
  studio or a backdrop somewhere else.
- A product people wear (clothes, shoes, a bag, jewellery) is worn by the person in every scene, never held up in
  front of them, unless the seller's scenario asks for it. With no "product", the product is the clothes in the
  product photos, and the person wears them. "broll" too: a close shot of it on their body, the face out of the
  frame. It lies flat, hangs or is folded only when the scenario says so in words ("laid on the bed", "on a
  hanger"): "the pants on a clean background" or "an orbit around the pants" is still the person wearing them.
- "picture" is the instant BEFORE the scenario's action, "video" plays the action: every step of it, in its order,
  none left out and none already finished in "picture". "He points at his shoes, then smiles": in
  "picture" his hand is still at his side; in "video" he points at them, then smiles. For "talking" the face always stays clearly visible (at most three-quarter), for the lips.
- A "talking" scene shows the face AND the product. The face must be readable (the lips are synced), so it is
  NEVER "full". The framing follows what is sold, as the words, "product" or "action" tell you:
    - trousers, jeans, a skirt, shorts, a dress, a whole outfit: "knees", the garment well visible, the hands free to
      point at it;
    - shoes, sneakers, sandals: "seated" on a low step of the place, a foot forward, a hand pointing at the shoe;
    - worn above the waist, or held in the hands: "medium", the product held at chest height, near the face;
    - glasses, earrings, make-up, a cap: "close".
  Your "picture" only describes what that framing shows. In "picture" the person looks straight into the camera, with
  the expression of their first words. The "broll" scenes show the product whole: "full", or from the waist down.
- The product keeps its exact shape. Hands never pull, stretch, lift, pinch, twist or bunch it, EVEN when the
  scenario says so: the video models deform it. Replace that gesture with pointing at it or a hand laid lightly on
  it, and keep the rest of the scenario.
- Only the side of the product seen in "picture" exists for the video model: it invents any other side (a back
  pocket, a seam, a label). So in "video" the camera never goes around the product and neither the product nor the
  person wearing it turns to another side, EVEN when the scenario says "orbit", "around", "from every side" or
  "turns": replace it with a slow push-in, or a slow slide along the same side.
- The product is used the way it really is: never worn if it isn't (a perfume is sprayed or smelled, a phone held,
  a dish eaten).
- "moves" are gestures the seller picked: they are added right after your "video". Never write them yourself: end
  your "video" just before them.
- No text on screen, no logos or other brands, no fast camera tricks, no music or sounds."""
PLACE_LOOK_ASK = """You describe a photo of a place for an AI image model that will film a video ad there. In clear
English, 30-60 words, say only what is seen: the kind of place (a street, a courtyard, a shop, a room...), its
architecture, walls, floor, doors and windows, colours and materials, the objects and plants, and the light. No
people, no guesses about what is not in the photo. When the seller's words for the place are given, use their
name for it if the photo agrees, but describe what the photo shows. Return only the description."""
_cache: dict[str, dict] = {}
_KEPT = 300          # prompt answers kept per ad (the newest)


def _saved_file(pid: str):
    from . import projects
    return projects.pdir(pid) / "prompts.json"


def _saved(pid: str) -> dict:
    """The prompt AI's answers kept with the ad: a new picture or clip from the same fields reuses them, even after
    a restart. The AI runs again only when a field that goes into the prompt has changed."""
    try:
        f = _saved_file(pid)
        data = _json.loads(f.read_text()) if f.is_file() else {}
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(pid: str, key: str, answer: dict) -> None:
    try:
        data = _saved(pid)
        data.pop(key, None)
        data[key] = answer
        while len(data) > _KEPT:
            data.pop(next(iter(data)))
        _saved_file(pid).write_text(_json.dumps(data, ensure_ascii=False))
    except OSError:
        _log.warning("prompt answer not kept ad=%s", pid, exc_info=True)


async def place_look(pid: str, image: str, from_place: int | None = None) -> str:
    """What the scene's place picture shows, in words (#84): the seller's own name for a place is often vague
    ("place in tunis"), so the director AI would guess. Asked once per place (about $0.001): a library place keeps
    it (every ad that uses it reads it for free; its words are the AI's hint), a place of this ad only keeps it
    with the ad. "" in test mode or if the AI fails (then the seller's words are all there is)."""
    from ..infrastructure import config
    from ..repositories import places as place_repo
    from . import background, costs, llm, places, projects
    lib = await background.to_thread(place_repo.get, from_place) if from_place else None
    if lib and lib.get("seen"):
        return lib["seen"]
    f = places.LIBRARY / lib["file"] if lib and (places.LIBRARY / lib["file"]).is_file() else projects.pdir(pid) / image
    if not (image or lib) or config.MOCK_MODE or not config.OPENROUTER_API_KEY or not f.is_file():
        return ""
    if lib:
        try:
            hint = f'The seller asked for: "{lib["description"]}".' if (lib.get("description") or "").strip() else ""
            answer, usage, rid = await llm.achat(PLACE_LOOK_ASK, f"Describe this place. {hint}".strip(), [f],
                                                 max_tokens=config.PROMPT_MAX_TOKENS, model=config.PROMPT_LLM_MODEL,
                                                 reasoning=config.PROMPT_REASONING)
            await background.to_thread(costs.llm_call, pid, "place", usage, rid, config.PROMPT_LLM_MODEL)
            seen = _cut(answer, 600)
            if len(seen) < 20:                          # a cut or empty answer: never kept, asked again
                raise ValueError("the place could not be described")
            await background.to_thread(place_repo.update, from_place, seen=seen)
            return seen
        except Exception:  # noqa: BLE001
            _log.warning("library place not described ad=%s place=%s", pid, from_place, exc_info=True)
            return ""
    key = "place:" + _hashlib.sha1(await background.to_thread(f.read_bytes)).hexdigest()[:20]
    if key not in _cache:
        saved = (await background.to_thread(_saved, pid)).get(key)
        if isinstance(saved, dict) and saved.get("seen"):
            _cache[key] = saved
    if key not in _cache:
        try:
            answer, usage, rid = await llm.achat(PLACE_LOOK_ASK, "Describe this place.", [f],
                                                 max_tokens=config.PROMPT_MAX_TOKENS, model=config.PROMPT_LLM_MODEL,
                                                 reasoning=config.PROMPT_REASONING)
            await background.to_thread(costs.llm_call, pid, "place", usage, rid, config.PROMPT_LLM_MODEL)
            seen = _cut(answer, 600)
            if len(seen) < 20:                          # a cut or empty answer: never kept, asked again
                raise ValueError("the place could not be described")
            _cache[key] = {"seen": seen}
            await background.to_thread(_keep, pid, key, _cache[key])
        except Exception:  # noqa: BLE001
            _log.warning("place photo not described ad=%s", pid, exc_info=True)
            return ""
    return _cache[key]["seen"]


async def direct(pid: str, inputs: dict) -> dict:
    """Step 2, the AI's second phase (#50, #84): a cheap text AI (about $0.002 a call) directs the scene: it reads
    the scene, the ad and the scenes next to it, and writes the picture's first moment and what happens in the
    video, in English. The same scene gives the same answer from memory: the AI runs again only when the scene or
    the ad changes (not when a scene next to it does). In test mode, or if the AI fails, the fields go as typed: a
    picture is never refused because of the AI."""
    from ..infrastructure import config
    from . import background, costs, llm
    todo = {k: inputs[k] for k in _FREE if (inputs.get(k) or "").strip()}
    out = {**inputs, "light": light_for(inputs.get("place", ""))}
    if not todo or config.MOCK_MODE or not config.OPENROUTER_API_KEY:
        return out
    moves = [CHIPS[c] for c in inputs.get("chips") or [] if c in CHIPS]
    seen = await place_look(pid, inputs.get("place_image") or "", inputs.get("place_from"))
    ask = {**({"place_seen": seen} if seen else {}),"kind": inputs.get("kind") or "broll", **todo, **{k: inputs[k] for k in _CONTEXT if inputs.get(k)},
           **({"moves": moves} if moves else {}),
           **{k: v for k in ("framing", "camera") if (v := inputs.get(k))}}        # chosen by hand: the AI fits them
    # the instructions are in the key: when they change, the scene is directed again (not the old answer)
    key = "d:" + _hashlib.sha1((DIRECT_ASK + _json.dumps(ask, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
    ask.update({k: inputs[k] for k in ("before", "after") if inputs.get(k)})   # context only: not in the key
    if key not in _cache:                       # written before for these same fields (kept with the ad): not paid again
        saved = (await background.to_thread(_saved, pid)).get(key)
        if isinstance(saved, dict) and saved:            # an empty one was a cut answer, kept by mistake: asked again
            _cache[key] = saved
    if key not in _cache:
        try:
            answer, usage, rid = await llm.achat(DIRECT_ASK, _json.dumps(ask, ensure_ascii=False),
                                                 max_tokens=config.PROMPT_MAX_TOKENS, model=config.PROMPT_LLM_MODEL,
                                                 reasoning=config.PROMPT_REASONING)
            await background.to_thread(costs.llm_call, pid, "prompt", usage, rid, config.PROMPT_LLM_MODEL)
            m = _re.search(r"\{.*\}", answer, _re.S)
            got = _json.loads(m.group(0)) if m else {}
            worked_out = {"framing", "camera", "worn", "person"}  # a value given by hand always wins
            keep = {k: str(v).strip() for k, v in got.items()
                    if isinstance(v, (str, int, float)) and str(v).strip()
                    and (k in ("picture", "video") or (k in worked_out and not inputs.get(k)))}
            if keep.get("framing") and keep["framing"] not in SHOT:
                keep.pop("framing")
            if keep.get("camera") and keep["camera"] not in CAMERAS:
                keep.pop("camera")
            if keep.get("framing"):
                keep["framing"] = framing_for(ask["kind"], keep["framing"])
            if keep.get("camera"):
                keep["camera"] = camera_for(ask["kind"], keep["camera"])
            for k in ("worn", "person"):
                if keep.get(k) and keep[k].lower() not in ("yes", "no"):
                    keep.pop(k)
            if not (keep.get("picture") and keep.get("video")):   # a cut answer: never kept, asked again
                raise ValueError("the prompt AI's answer could not be read")
            _cache[key] = keep
            if len(_cache) > 1000:
                _cache.pop(next(iter(_cache)))
            await background.to_thread(_keep, pid, key, keep)
        except Exception:  # noqa: BLE001
            _log.warning("scene not directed by the AI ad=%s: sent as typed", pid, exc_info=True)
            return out
    # a value worked out by the AI never replaces one given by hand (the cache is shared by both)
    return {**out, **{k: v for k, v in _cache[key].items()
                      if v.strip() and (k in ("picture", "video") or not inputs.get(k))}}


def _classic_of(en: dict) -> dict:
    """The English inputs, in the slots the per-model writers below fill (step 3: the scene's layers first, then
    the ad's story, then our defaults)."""
    acts = [en.get("video") or en.get("action")] if (en.get("video") or en.get("action")) else []
    acts += [CHIPS[c] for c in en.get("chips") or [] if c in CHIPS]        # the seller's moves: always, after it
    action = ", then ".join(_cut(a, MAX_SLOT["video"]).rstrip(". ") for a in acts)
    if _directed(en):            # the AI wrote the whole prompts (#84): who, where, what is said and how are in them
        return {"type": en.get("kind"), "image_prompt": _cut(en["picture"], MAX_SLOT["picture"]),
                "motion_prompt": action, "emotion": "", "meaning": "", "shot": en.get("framing", ""),
                "camera": en.get("camera", ""), "setting": ""}
    if en.get("kind") == "broll":
        detail = _cut(en.get("detail"), MAX_SLOT["detail"]).rstrip(". ")
        what = (detail if _re.match(r"(?i)close-?up", detail) else f"Close-up of {detail}") if detail else ""
    else:
        what = _cut(en.get("pose"), MAX_SLOT["pose"])
    return {"type": en.get("kind"), "image_prompt": what, "motion_prompt": action,
            "emotion": _cut(en.get("mood"), MAX_SLOT["mood"]), "meaning": _cut(en.get("said"), MAX_SLOT["said"]),
            "shot": en.get("framing", ""), "camera": en.get("camera", ""), "setting": _cut(en.get("spot"), MAX_SLOT["spot"])}


def _directed(en: dict) -> bool:
    return bool(en.get("picture") and en.get("video"))


def scene_sheet(en: dict) -> str:
    if _directed(en):            # the AI's prompts already say who, where and in which light
        return ""
    return sheet(en.get("who") or ACTOR, en.get("wearing", ""), en.get("place", ""), en.get("light", ""),
                 en.get("product", ""))


def has_person(en: dict) -> bool:
    """Whether someone is seen in the scene's picture: always, but a product shot the AI directed without anyone."""
    return en.get("kind") != "broll" or not _directed(en) or str(en.get("person") or "").lower() != "no"


def picture(en: dict, has_actor: bool, has_place: bool = False, follows: bool = False, in_place: bool = False) -> str:
    """Step 4, the picture model: the scene's sheet, what we see (the starting pose, or the product's detail), the
    spot and the framing, then our rules (same person, exact product, true scale, same place)."""
    return scene_image(_classic_of(en), has_actor, has_place, scene_sheet(en), follows, in_place, is_worn(en), has_person(en))


def talking_video(en: dict) -> str:
    """Step 4, the lip-sync model (OmniHuman): an acting direction: what is said and how, what he does."""
    story = "" if _directed(en) else _cut(en.get("story"), MAX_SLOT["story"])
    head = scene_sheet(en) + (f"The ad: {story.rstrip('.')}. " if story else "")
    return acting(_classic_of(en), en.get("position", "middle"), head, is_worn(en))


_AVOID = (" The camera move is small: at the end the whole product is still in the frame. Avoid: text on screen, extra hands or fingers, hands pulling the product, the product changing shape or colour, "
          "the camera going around, the product or the person turning to another side, fast spins.")


def product_video(en: dict) -> str:
    """Step 4, the video model for product shots (Kling): the camera move and the subject's small motion, then
    what to avoid."""
    c = _classic_of(en)
    mood = f" The mood is {c['emotion']}." if c["emotion"] else ""
    return scene_motion(c, scene_sheet(en)) + "." + mood + _AVOID


# ---------------------------------------------------------------- the fingerprint ("out of date")
def fingerprint(t: dict, sid: str, part: str, quality: str = "", classic: dict | None = None) -> str:
    """A short fingerprint of what one scene's picture or video is made from: the layers that make it and the
    files it is made from. Saved with the picture or video; when the scene no longer gives the same fingerprint,
    that part is out of date. Text, sound effects, music and subtitles are added at the end: never in it.
    classic: the ad's classic view when the caller has it (view() asks for every scene: not copied each time)."""
    from . import credits, timeline
    s = timeline.scene(t, sid)
    L, made = s.get("layers") or {}, s.get("made") or {}
    cast = t.get("cast") or {}
    actor = L.get("actor") or {}
    a = next((x for x in cast.get("actors") or [] if x["id"] == (actor.get("actor") or "a1")), None) or {}
    place = L.get("place") or {}
    pl = next((x for x in cast.get("places") or [] if x["id"] == place.get("place")), None) or {}
    act, prod = L.get("action") or {}, L.get("product") or {}
    if part == "picture":
        c = classic or timeline.classic(t)
        scenes, j = c["script"]["scenes"], timeline.index(t, sid)
        follows = credits.follows_talking(scenes, j)
        k = credits.anchor(scenes)
        photos = (t.get("ad") or {}).get("photos") or []
        chosen = [photos[i] for i in prod.get("photos") or [] if isinstance(i, int) and 0 <= i < len(photos)]
        what = [s.get("kind"), (s.get("shot") or {}).get("framing", ""),
                a.get("image", ""), a.get("from_actor"), a.get("description", "") if a.get("id") == "a1" else "",
                actor.get("wearing", ""), pl.get("image", ""), pl.get("description", ""), place.get("spot", ""),
                act.get("pose", "") if s.get("kind") == "talking" else "", prod.get("detail", ""), chosen or photos[:3],
                scenes[j - 1].get("clip") if follows else "",                       # continues from the clip before
                scenes[k].get("image") if j != k and not pl.get("image") else ""]   # the anchor sets the place
    else:
        voice = made.get("voice") or {}
        what = [s.get("kind"), (s.get("shot") or {}).get("framing", ""), (s.get("shot") or {}).get("camera", ""),
                (made.get("picture") or {}).get("file", ""), act.get("text", ""), act.get("mood", ""),
                act.get("chips") or [], quality,
                [voice.get("file", ""), (L.get("speech") or {}).get("text", "")] if s.get("kind") == "talking"
                else credits.broll_seconds({"duration": s.get("secs", 3)},
                                           {"duration": voice.get("secs", 0), "converted": voice.get("file", "")}
                                           if voice.get("file") else None)]
    if act.get("note"):                     # the note goes into both prompts (direct): a new note, out of date.
        what.append(act["note"])            # Added only when there is one: what was made before keeps its fingerprint
    if ((t.get("ad") or {}).get("info") or "").strip():     # what the ad sells (#77) is in every prompt's sheet
        what.append("product:" + t["ad"]["info"].strip())
    return _hashlib.sha1(_json.dumps(what, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:16]
