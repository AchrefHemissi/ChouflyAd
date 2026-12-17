"""Our prompts stay on the server: the browser files never contain them, and empty fields use the defaults."""
from pathlib import Path

from app.services import prompts

REPO = Path(__file__).resolve().parents[2]
# Everything the browser can get: the frontend's sources (without its installed packages and build output).
BROWSER_FILES = [p for p in (REPO / "frontend").rglob("*") if not {"node_modules", "dist"} & set(p.parts)]


def test_no_prompt_is_shipped_to_the_browser():
    shipped = "\n".join(p.read_text(encoding="utf-8") for p in BROWSER_FILES
                        if p.suffix in {".js", ".ts", ".tsx", ".html", ".css"})
    secrets = [prompts.ACTOR, *prompts.SCENE.values(), *prompts.MOTION.values(), prompts.MOTION_FALLBACK,
               prompts._SAME_PRODUCT, prompts._SAME_PERSON, *prompts.ACTING.values(), prompts._SAME_PLACE]
    for text in secrets:
        assert text[:40] not in shipped, f"a server prompt is in the web files: {text[:40]}…"


def test_empty_fields_use_the_defaults():
    assert prompts.actor_image({"actor_prompt": ""}).startswith(prompts.ACTOR)
    talking = prompts.scene_image({"type": "talking", "image_prompt": ""}, has_actor=True)
    assert talking.startswith(prompts._FACE + prompts.SCENE["talking"]) and "same person" in talking
    broll = prompts.scene_image({"type": "broll", "image_prompt": "  "}, has_actor=False)
    assert broll.startswith(prompts.SCENE["broll"]) and prompts._SAME_PERSON not in broll
    assert prompts.scene_motion({"type": "broll", "motion_prompt": ""}).startswith(prompts.MOTION["broll"])


def test_typed_text_replaces_the_default_but_keeps_the_quality_rules():
    p = prompts.scene_image({"type": "talking", "image_prompt": "On a beach in Hammamet"}, has_actor=True)
    assert p.startswith(prompts._FACE + "On a beach in Hammamet") and "match the product reference images exactly" in p


def test_talking_scene_gets_acting_direction():
    from app.services import prompts
    first = prompts.acting({"type": "talking", "motion_prompt": ""}, "first")
    assert "attention" in first and "never frozen" in first
    own = prompts.acting({"type": "talking", "motion_prompt": "He laughs and shows the pocket"}, "last")
    assert own.startswith("He laughs and shows the pocket") and "never frozen" in own


def test_scenes_share_the_first_scene_place():
    from app.services import generators, prompts
    p = {"script": {"scenes": [{"type": "talking", "image": "images/scene0_0.jpg"},
                               {"type": "broll", "image": ""}, {"type": "talking", "image": ""}]}}
    assert generators._place_reference(p, 0) == ""
    assert generators._place_reference(p, 1) == "images/scene0_0.jpg"
    assert generators._position(p["script"]["scenes"], 0) == "first"
    assert generators._position(p["script"]["scenes"], 2) == "last"
    assert "filmed for real in the place" in prompts.scene_image({"type": "broll"}, True, has_place=True)
    assert "same place" in prompts.scene_image({"type": "talking"}, True, has_place=True)
    assert "same place" not in prompts.scene_image({"type": "talking"}, True)
