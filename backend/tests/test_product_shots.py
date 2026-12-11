"""Product shots: one precise detail of one product, tied to the words, and the place at its true scale.

Without a precise instruction, the image model got "close-up of the product... same background" and pasted the
whole wide place behind a close-up: the actor looked like a giant (seen on 2026-12-11, #38)."""
from app.services import prompts, scenario


def test_an_instruction_names_one_detail_of_one_product():
    assert scenario.detail_prompt("a close-up of the grey piping down the side", "photo 2: the black baggy pants") == \
        "Close-up of the grey piping down the side (photo 2: the black baggy pants)"
    assert scenario.detail_prompt("the soft cotton of the black t-shirt", "photo 1: the black t-shirt") == \
        "Close-up of the soft cotton of the black t-shirt (photo 1)"          # the name isn't repeated
    assert scenario.detail_prompt("", "photo 1") == ""


def test_each_part_of_a_long_product_block_shows_its_own_detail():
    ws = ("Qmach coton ma yetkamech w ma ysakhanch fi sif w el bande el griza tji 3al jnab mel fou9 lel louta "
          "w taille haute confortable barcha barcha tnajem tlabsou kol nhar fil khedma wala fil sport").split()   # > 10 s
    blocks = [{"first": 0, "last": len(ws) - 1, "type": "broll", "product": "photo 2: the black baggy pants",
               "details": ["the cotton fabric, a hand pinching it", "the grey piping down the side"]}]
    end = len(ws) + 2                                                   # the ad ends on a talking call to action
    sc = scenario.to_script(["Ya", "jme3a"] + ws + ["Commandi", "tawa"],
                            [{"first": 0, "last": 1, "type": "talking"}, {**blocks[0], "first": 2, "last": end - 1},
                             {"first": end, "last": end + 1, "type": "talking"}])
    shots = [s for s in sc["scenes"] if s["type"] == "broll"]
    assert len(shots) >= 2, "the block should be long enough to be cut in parts"
    assert all(s["image_prompt"].startswith("Close-up of ") for s in shots)        # no part is left without one
    assert shots[0]["image_prompt"] != shots[1]["image_prompt"]                    # never the same picture twice


def test_a_talking_block_keeps_its_pose():
    sc = scenario.to_script(["Ya", "jme3a", "chouf"], [{"first": 0, "last": 2, "type": "talking",
                                                        "pose": "He smiles at the camera, hands open"}])
    assert sc["scenes"][0]["image_prompt"] == "He smiles at the camera, hands open"


def test_the_product_shot_prompt_frames_the_product_and_keeps_the_place_at_its_true_scale():
    p = prompts.scene_image({"type": "broll", "image_prompt": "Close-up of the grey piping"}, True, has_place=True,
                            in_place=True)
    assert p.startswith("Close-up of the grey piping") and "face is out of the frame" in p
    assert "true scale" in p and "same place" in p and "real size" in p
    assert "same location, background" not in p                         # the wording that pasted the whole place
    follow = prompts.scene_image({"type": "broll", "image_prompt": "Close-up of the pocket"}, True, follows=True)
    assert "framed on the product" in follow and "true scale" in follow


def test_no_default_names_a_place_the_ad_isnt_in():
    assert "street" not in prompts.SCENE["broll"].lower() and "tunis" not in prompts.SCENE["broll"].lower()


def test_talking_scenes_are_unchanged():
    t = prompts.scene_image({"type": "talking", "image_prompt": ""}, True, has_place=True)
    assert "face is out of the frame" not in t and "same place" in t
