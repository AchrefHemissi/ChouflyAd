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
    # used only when a product shot has no instruction of its own (the planner writes one for each: jobs.ensure_direction)
    "broll": "Close-up of the main detail of the product from the photos, the camera at the product's height",
}

# How the actor acts in a talking scene (OmniHuman v1.5 follows a short English direction).
# The face and lips already follow the voice; this gives the body something to do that fits the line.
ACTING = {
    "first": "He grabs attention: lifts his eyebrows, smiles, leans slightly toward the camera "
             "and opens his hand as if telling a friend something new",
    "middle": "He explains with natural hand gestures, points to the clothes he is wearing, "
              "nods when he stresses a word",
    "last": "He invites the viewer to buy: points at the camera with a confident smile, then a small nod",
}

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
_MOTION_STYLE = (", photorealistic, smooth motion, keep the clothes exactly as in the image, "
                 "nobody talks on screen (the voice is added later)")
# the framing a scenario block asks for, in the words the image model understands
SHOT = {"medium": "medium shot from the waist up, hands visible",
        "full": "full body shot from head to shoes",
        "close": "close-up shot"}
_SAME_PLACE = ("Keep exactly the same place, background, light and time of day as the last reference image, "
               "and the person wears exactly the same clothes as in that image, so this shot belongs to the same "
               "video. ")
_ACTING_STYLE = (". Expressive face that matches the tone of his voice, natural head and shoulder movement, "
                 "never frozen, keeps eye contact with the camera, stable camera, realistic")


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


_IN_PLACE = ("The scene happens in the place shown in the last reference image: the same location, background "
             "and light, seen from the angle this shot needs. ")
_FOLLOWS = ("This shot comes right after the last reference image, a frame of the video: the same moment, the same "
            "person, clothes, place and light, now framed on the product. ")
# A product shot is taken close to the product. Told "the same background", the image models paste the whole wide
# place behind a close-up and the person looks like a giant: say what a real camera this close would see instead.
_PRODUCT_FRAME = "The product fills most of the frame and the face is out of the frame. "
_CLOSE_PLACE = ("It happens in the same place and light as the last reference image, but seen the way a real camera "
                "this close sees it: only a small, nearby part of that place shows behind the product (a bit of wall, "
                "floor or doorway), at its true scale, softly out of focus. Never the whole place shrunk behind the "
                "person: the person keeps their real size. ")
_CLOSE_SCALE = ("The background is only the small part of the place a camera this close would see, at its true scale, "
                "softly out of focus. ")


def scene_image(scene: dict, has_actor: bool, has_place: bool = False, sheet: str = "", follows: bool = False,
                in_place: bool = False) -> str:
    """Prompt for a scene still: the sheet + what we see + same person + same product (+ same place as scene 1)."""
    what = (scene.get("image_prompt") or "").strip() or SCENE.get(scene.get("type"), SCENE["talking"])
    setting = (scene.get("setting") or "").strip().rstrip(".")
    if setting:
        what = f"{what.rstrip('. ')}, {setting}"
    shot = SHOT.get(scene.get("shot") or "")
    if shot:
        what = f"{what.rstrip('. ')}, {shot}"
    if scene.get("type") == "broll":            # close to the product: the framing and the true scale of the place
        place = (_FOLLOWS + _CLOSE_SCALE) if follows else _CLOSE_PLACE if (in_place or has_place) else _CLOSE_SCALE
        return sheet + f"{what}. " + _PRODUCT_FRAME + (_SAME_PERSON if has_actor else "") + place + _SAME_PRODUCT
    return (sheet + f"{what}. " + (_SAME_PERSON if has_actor else "")
            + (_FOLLOWS if follows else _IN_PLACE if in_place else _SAME_PLACE if has_place else "")
            + _SAME_PRODUCT)


def acting(scene: dict, position: str, sheet: str = "") -> str:
    """Direction for a talking clip. position: "first", "middle" or "last" talking scene of the ad.
    In a talking scene, the advanced editor's "what he does" field (motion_prompt) replaces the default."""
    what = (scene.get("motion_prompt") or "").strip() or ACTING.get(position, ACTING["middle"])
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
