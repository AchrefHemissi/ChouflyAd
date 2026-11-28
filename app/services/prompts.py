"""The prompts sent to the image and video models. Server-side only: never sent to the browser.

In an ad's script, an empty actor_prompt / image_prompt / motion_prompt means "use our default".
The person can still type their own text in the advanced editor; it then replaces the default
part, and the quality instructions below are always added around it.
"""

# --- defaults for an empty field ---------------------------------------------------------------
ACTOR = ("Photorealistic young Tunisian man, 25, athletic build, short dark hair, light beard, "
         "friendly confident expression, natural skin, shot on iPhone, natural daylight")

SCENE = {
    "talking": "The same person wearing the product from the photos, sunny street in Tunis, "
               "natural light, medium shot, looking at the camera",
    "broll": "Close-up of the product from the photos, premium lighting, clean background",
}

MOTION = {
    "broll": "slow cinematic orbit around the product",
}
MOTION_FALLBACK = "slow cinematic camera push-in"

# --- quality instructions, always added ---------------------------------------------------------
_ACTOR_STYLE = ", vertical portrait photo, plain background, looking at camera, photorealistic"
_SAME_PERSON = "The person must be exactly the same person as in the first reference image. "
_SAME_PRODUCT = ("Any clothing or product shown must match the product reference images exactly "
                 "(same cut, colour, seams, piping and details). Photorealistic, vertical 9:16 phone photo, "
                 "no text, no logos.")
_MOTION_STYLE = ", photorealistic, smooth motion, keep the clothes exactly as in the image"


def actor(script: dict) -> str:
    return (script.get("actor_prompt") or "").strip() or ACTOR


def actor_image(script: dict) -> str:
    """Prompt for the actor portrait."""
    return actor(script) + _ACTOR_STYLE


def scene_image(scene: dict, has_actor: bool) -> str:
    """Prompt for a scene still: what we see + same person + same product."""
    what = (scene.get("image_prompt") or "").strip() or SCENE.get(scene.get("type"), SCENE["talking"])
    return f"{what}. " + (_SAME_PERSON if has_actor else "") + _SAME_PRODUCT


def scene_motion(scene: dict) -> str:
    """Prompt for a product-shot clip: how the camera and subject move."""
    how = (scene.get("motion_prompt") or "").strip() or MOTION.get(scene.get("type"), MOTION_FALLBACK)
    return how + _MOTION_STYLE
