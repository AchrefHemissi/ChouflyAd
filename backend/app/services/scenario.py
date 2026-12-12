"""The scenario: the person's own Derja text, planned into blocks by an AI that understands it.

A block is a piece of the text that is recorded and generated in one go:
- "talking": the actor says it to the camera (one lip-sync clip), up to about 12 seconds;
- "broll":   a shot with the voice over it (the product, a place, anything), no lip-sync, up to 10 seconds.

Phase 1 of the AI (#50): it fills only what the person sees and can change: where each block starts and ends,
its kind, and its scenario (what we see and what happens), in the seller's language. Nothing hidden: the
framing, the camera move, the pose, the mood and the place are worked out from these when a picture or a video
is made (phase 2, prompts.english).

The words always stay the person's own: the AI only says where each block starts and ends
(word numbers), so it can't rewrite or drop anything.
"""
import json
import logging
import re

from ..infrastructure import config
from . import costs, llm, prompts, script_writer
from .errors import AppError, provider_error

log = logging.getLogger("choufly.scenario")

TALKING_MAX, BROLL_MAX = 12.0, 10.0      # seconds, at script_writer.WORDS_PER_SEC

SYSTEM = f"""You plan short vertical video ads for Tunisian brands. The seller wrote the voice text in Tunisian
Derja (Arabic script, Latin letters/Arabizi, or mixed with French). You split it into BLOCKS and write the
scenario of each one. The seller reads and edits your scenarios: write them in the language asked at the end of
the message, short and concrete (they are put into English for the image and video models later).

The text comes as numbered words: [0]word [1]word ... Every word belongs to exactly one block, in order,
with no gap and no overlap. A block is given by the number of its first and last word.

BLOCK TYPES
- "talking": the actor says these words to the camera (lip-synced). Consecutive talking sentences stay in ONE
  block so the speech flows: about 4 to {TALKING_MAX:.0f} seconds ({script_writer.WORDS_PER_SEC} words per second).
  NEVER put two talking blocks next to each other unless together they are longer than that: merge them.
  Split a longer passage at the end of a sentence. The first block (the hook) and the last block (call to action)
  are talking.
- "broll": the words describe a product detail (fabric, cut, fit, colour, a price of one item) or a moment
  without the speaker. We show the product (or the place, the scene), the voice plays over it, nobody talks on screen. 3 to {BROLL_MAX:.0f} seconds.
Change the type only where the picture should really change. Usually 3 to 6 blocks for a 30-second ad.

FOR EACH BLOCK write "scenario", in the seller's language: one or two short sentences the seller can read and
change, saying what we see and what happens, in the order it happens:
- talking: where in the place the person is, how they stand, and the ONE clear thing they do with the product as
  they say these words, with the feeling (e.g. "By the shop window, smiling, he points at his baggy pants and
  pinches the fabric when he says the price"). At most two movements.
- broll: what the camera shows up close, from the attached photos, matching what these words say (the fabric, a
  hand pinching it; the waistband; a stripe, a pocket, a logo; the whole outfit for the price of a set) and how the
  camera or the subject moves (e.g. "Close-up of the grey piping down the side of the black baggy pants, the camera
  slowly moves along it"). The face is out of the frame.
Same person, same place, same clothes in every block. Avoid hands handling small objects, readable text, fast
spins. Write nothing else: no labels, no framing names, no camera jargon beyond plain words.

Return ONLY valid JSON, no markdown:
{{"blocks": [{{"first": 0, "last": 14, "type": "talking", "scenario": "..."}},
  {{"first": 15, "last": 24, "type": "broll", "scenario": "..."}}]}}
"""


# Ad formats: proven structures the plan follows (Higgsfield ships the same kinds as templates).
FORMATS = {
    "try_on": ("TRY-ON. The actor wears the products and shows them on the body: hook to the camera, then each item "
               "worn (fit, fabric, cut) as product shots, a turn or a walk to show the whole look, then the offer and "
               "the call to action to the camera."),
    "review": ("PRODUCT REVIEW. A real person's honest opinion: hook with a strong claim to the camera, mostly talking "
               "blocks (the experience, why it's worth it), short product shots on each feature, the price, then the "
               "call to action."),
    "unboxing": ("UNBOXING. The product is discovered: hook with curiosity, opening/revealing the product (product "
                 "shots of the reveal and the details), first reaction to the camera, the price, the call to action."),
    "offer": ("OFFER. Built around the deal: hook on the deal itself, quick product shots of what is in it, the prices "
              "and the saving shown on screen, urgency (limited stock / today only) and the call to action."),
}


def words(text: str) -> list[str]:
    return (text or "").split()


def numbered(ws: list[str]) -> str:
    return " ".join(f"[{i}]{w}" for i, w in enumerate(ws))


def _clean(s, n: int) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def to_script(ws: list[str], blocks: list[dict]) -> dict:
    """The AI's blocks (word numbers) -> the app's script: one line and one scene per block.
    Gaps and overlaps are closed, every word is kept, a block too long for its clip is cut."""
    n = len(ws)
    if not n:
        raise AppError("script_empty")
    good = []
    for b in blocks or []:
        try:
            first, last = int(b.get("first", 0)), int(b.get("last", 0))
        except (TypeError, ValueError):
            continue
        good.append({**b, "first": max(0, min(first, n - 1)), "last": max(0, min(last, n - 1))})
    good.sort(key=lambda b: b["first"])
    spans, start = [], 0
    for k, b in enumerate(good):
        end = n - 1 if k == len(good) - 1 else max(start, min(b["last"], good[k + 1]["first"] - 1))
        if b["last"] < start and k < len(good) - 1:
            continue                                   # swallowed by the block before
        spans.append((start, end, b))
        start = end + 1
        if start >= n:
            break
    if not spans:
        spans = [(0, n - 1, {"type": "talking"})]
    spans = merge_talking(ws, spans)

    lines, scenes = [], []
    for a, z, b in spans:
        kind = b.get("type") if b.get("type") in ("talking", "broll") else "talking"
        text = script_writer._clean_end(" ".join(ws[a:z + 1]))
        top = TALKING_MAX if kind == "talking" else BROLL_MAX
        for part in script_writer._cut_long(text, top):
            lines.append({"text": script_writer._clean_end(part)})
            # only what the person sees: the words, the kind, the scenario (the "action" layer)
            scenes.append({"type": kind, "line": len(lines) - 1, "image_prompt": "", "duration": 3,
                           "motion_prompt": _clean(scenario_of(b), 1000), "overlay": "", "cue": "",
                           "meaning": "", "emotion": "", "shot": "", "camera": "", "setting": "", "subtitles": True})
    # the hook and the call to action are said to the camera
    for j in (0, len(scenes) - 1):
        if scenes[j]["type"] != "talking":
            scenes[j]["type"] = "talking"
    secs = sum(script_writer.seconds(l["text"]) for l in lines)
    return {"actor_prompt": "", "sheet": {}, "lines": lines, "scenes": scenes, "seconds": round(secs, 1), "story": ""}


def scenario_of(b: dict) -> str:
    """A block's scenario ("action" in plans made before #50)."""
    return b.get("scenario") or b.get("action") or ""


def _join(a: str, b: str, sep: str) -> str:
    a, b = (a or "").strip().rstrip("."), (b or "").strip()
    return f"{a}{sep}{b}" if a and b else a or b


def merge_talking(ws: list[str], spans: list[tuple]) -> list[tuple]:
    """Talking blocks that follow each other become one block (one lip-sync clip for the whole passage),
    as long as it stays within TALKING_MAX. Its scenarios are done one after the other."""
    out: list[tuple] = []
    for a, z, b in spans:
        if out:
            pa, pz, pb = out[-1]
            both = pb.get("type") == "talking" and b.get("type") == "talking"
            if both and script_writer.seconds(" ".join(ws[pa:z + 1])) <= TALKING_MAX:
                m = {**pb, "scenario": _join(scenario_of(pb), scenario_of(b), ", then ")}
                out[-1] = (pa, z, m)
                continue
        out.append((a, z, b))
    return out


def _mock_blocks(ws: list[str]) -> list[dict]:
    """Test mode: the free cutter's lines, with our default acting as their scenario."""
    sc = script_writer.split_text(" ".join(ws), "long")
    blocks, at = [], 0
    for i, line in enumerate(sc["lines"]):
        k = len(line["text"].split())
        s = sc["scenes"][i]
        pos = "first" if i == 0 else "last" if i == len(sc["lines"]) - 1 else "middle"
        blocks.append({"first": at, "last": at + k - 1, "type": s["type"],
                       "scenario": prompts.ACTING[pos] if s["type"] == "talking"
                       else f"Close-up of the product these words describe: {line['text']}"})
        at += k
    return blocks


LANGUAGES = {"fr": "French", "en": "English", "ar": "Arabic (the Tunisian way of saying it, simply)"}


def plan(text: str, brand: str = "", info: str = "", photos=None, pid: str = "", fmt: str = "auto",
         lang: str = "fr") -> dict:
    ws = words(text)
    if not ws:
        raise AppError("script_empty")
    if config.MOCK_MODE:
        costs.llm_call(pid, "plan", {"prompt_tokens": 3000, "completion_tokens": 1200})   # what it would cost
        return to_script(ws, _mock_blocks(ws))
    guide = f"Ad format to follow: {FORMATS[fmt]}\n\n" if fmt in FORMATS else ""
    text_in = (guide + f"Brand: {brand}\nWhat the seller says about the products (context only, may be empty):\n{info}\n\n"
               f"The attached images are the products.\n\nThe ad's voice text, numbered:\n{numbered(ws)}\n\n"
               f"Write the scenarios in {LANGUAGES.get(lang, LANGUAGES['fr'])}.")
    answer, usage, rid = llm.chat(SYSTEM, text_in, list(photos or [])[:3])
    costs.llm_call(pid, "plan", usage, rid)
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
        blocks = got["blocks"]
    except (ValueError, KeyError, TypeError):
        got, blocks = {}, None
    if not blocks:
        raise provider_error("openrouter", text=f"unusable plan: {answer[:300]}")
    return to_script(ws, blocks)
