"""The scenario: the person's own Derja text, cut into blocks (the assistant makes the scenes now, #54).

A block is a piece of the text that is recorded and generated in one go:
- "talking": the actor says it to the camera (one lip-sync clip), up to about 12 seconds;
- "broll":   a shot with the voice over it (the product, a place, anything), no lip-sync, up to 10 seconds.

A block is given by its first and last word, so the words always stay the person's own. FORMATS are the kinds
of ad the assistant can follow.
"""
import re

from . import script_writer
from .errors import AppError

TALKING_MAX, BROLL_MAX = 12.0, 10.0      # seconds, at script_writer.WORDS_PER_SEC

# Ad formats: proven structures the assistant follows (Higgsfield ships the same kinds as templates).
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
