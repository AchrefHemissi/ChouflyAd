"""Our prompts stay on the server: the browser files never contain them, and empty fields use the defaults."""
from pathlib import Path

from app.services import prompts

WEB = Path(__file__).resolve().parents[1] / "web"


def test_no_prompt_is_shipped_to_the_browser():
    shipped = "\n".join(p.read_text(encoding="utf-8") for p in WEB.rglob("*") if p.suffix in {".js", ".html", ".css"})
    secrets = [prompts.ACTOR, *prompts.SCENE.values(), *prompts.MOTION.values(), prompts.MOTION_FALLBACK,
               prompts._SAME_PRODUCT, prompts._SAME_PERSON]
    for text in secrets:
        assert text[:40] not in shipped, f"a server prompt is in the web files: {text[:40]}…"


def test_empty_fields_use_the_defaults():
    assert prompts.actor_image({"actor_prompt": ""}).startswith(prompts.ACTOR)
    talking = prompts.scene_image({"type": "talking", "image_prompt": ""}, has_actor=True)
    assert talking.startswith(prompts.SCENE["talking"]) and "same person" in talking
    broll = prompts.scene_image({"type": "broll", "image_prompt": "  "}, has_actor=False)
    assert broll.startswith(prompts.SCENE["broll"]) and "same person" not in broll
    assert prompts.scene_motion({"type": "broll", "motion_prompt": ""}).startswith(prompts.MOTION["broll"])


def test_typed_text_replaces_the_default_but_keeps_the_quality_rules():
    p = prompts.scene_image({"type": "talking", "image_prompt": "On a beach in Hammamet"}, has_actor=True)
    assert p.startswith("On a beach in Hammamet") and "match the product reference images exactly" in p
