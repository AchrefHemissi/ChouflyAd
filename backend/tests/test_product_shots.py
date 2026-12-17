"""Product shots: the scenario says what the camera shows; the place stays at its true scale.

Without a precise instruction, the image model got "close-up of the product... same background" and pasted the
whole wide place behind a close-up: the actor looked like a giant (seen on 2026-12-11, #38)."""
from app.services import prompts, scenario


def test_each_part_of_a_long_product_block_keeps_its_scenario():
    ws = ("Qmach coton ma yetkamech w ma ysakhanch fi sif w el bande el griza tji 3al jnab mel fou9 lel louta "
          "w taille haute confortable barcha barcha tnajem tlabsou kol nhar fil khedma wala fil sport").split()   # > 10 s
    end = len(ws) + 2                                                   # the ad ends on a talking call to action
    sc = scenario.to_script(["Ya", "jme3a"] + ws + ["Commandi", "tawa"],
                            [{"first": 0, "last": 1, "type": "talking"},
                             {"first": 2, "last": end - 1, "type": "broll", "scenario": "Close-up of the cotton, a hand pinches it"},
                             {"first": end, "last": end + 1, "type": "talking"}])
    shots = [s for s in sc["scenes"] if s["type"] == "broll"]
    assert len(shots) >= 2, "the block should be long enough to be cut in parts"
    assert all(s["motion_prompt"] == "Close-up of the cotton, a hand pinches it" for s in shots)
    assert all(s["image_prompt"] == "" for s in shots)          # #50: the picture is worked out in phase 2


def test_the_plan_fills_only_what_the_person_sees():
    sc = scenario.to_script(["Ya", "jme3a", "chouf"], [{"first": 0, "last": 2, "type": "talking", "pose": "hands open",
                                                        "scenario": "He smiles at the camera", "emotion": "happy",
                                                        "shot": "close", "camera": "handheld", "overlay": "49 DT"}])
    s = sc["scenes"][0]
    assert s["motion_prompt"] == "He smiles at the camera"
    assert not any(s[k] for k in ("image_prompt", "emotion", "shot", "camera", "setting", "overlay", "cue", "meaning"))
    assert sc["sheet"] == {} and sc["story"] == ""


def test_the_product_shot_prompt_frames_the_product_and_keeps_the_place_at_its_true_scale():
    p = prompts.scene_image({"type": "broll", "image_prompt": "Close-up of the grey piping"}, True, has_place=True,
                            in_place=True)
    assert p.startswith("Close-up of the grey piping") and "face is out of the frame" in p
    assert "true scale" in p and "filmed for real in the place" in p and "real size" in p
    assert "never paste it behind the product" in p                     # the place picture is a guide, not a backdrop
    assert "same location, background" not in p                         # the wording that pasted the whole place
    follow = prompts.scene_image({"type": "broll", "image_prompt": "Close-up of the pocket"}, True, follows=True)
    assert "framed on the product" in follow and "true scale" in follow


def test_no_default_names_a_place_the_ad_isnt_in():
    assert "street" not in prompts.SCENE["broll"].lower() and "tunis" not in prompts.SCENE["broll"].lower()


def test_talking_scenes_are_unchanged():
    t = prompts.scene_image({"type": "talking", "image_prompt": ""}, True, has_place=True)
    assert "face is out of the frame" not in t and "same place" in t
