"""The scenario: the person's own Derja text, planned into blocks by an AI that understands it.

A block is a piece of the text that is recorded and generated in one go:
- "talking": the actor says it to the camera (one lip-sync clip), up to about 12 seconds;
- "broll":   a product shot with the voice over it, no lip-sync, up to 10 seconds.

For each block the AI writes, in the seller's language so they can read and change it (#49): the tone, one action
that fits the words, the starting pose (the video continues the pose it starts from), the framing, and an
on-screen label with the word it appears on; and the ad's story. The English for the models is written from these
when a picture or video is made (prompts.english).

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
SHOTS = ("medium", "full", "close")
# camera moves the video models know well (Higgsfield's guides describe the shot the same way)
CAMERAS = ("static", "slow push-in", "slow pull-out", "slow orbit", "slow pan", "handheld", "tracking")

SYSTEM = f"""You plan short vertical video ads for Tunisian brands. The seller wrote the voice text in Tunisian
Derja (Arabic script, Latin letters/Arabizi, or mixed with French). You split it into BLOCKS and direct each one.
The seller reads and edits your directions: write them in the language asked at the end of the message, short and
concrete (they are put into English for the video models later).

The text comes as numbered words: [0]word [1]word ... Every word belongs to exactly one block, in order,
with no gap and no overlap. A block is given by the number of its first and last word.

BLOCK TYPES
- "talking": the actor says these words to the camera (lip-synced). Consecutive talking sentences stay in ONE
  block so the speech flows: about 4 to {TALKING_MAX:.0f} seconds ({script_writer.WORDS_PER_SEC} words per second).
  NEVER put two talking blocks next to each other unless together they are longer than that: merge them.
  Split a longer passage at the end of a sentence. The first block (the hook) and the last block (call to action)
  are talking.
- "broll": the words describe a product detail (fabric, cut, fit, colour, a price of one item). We show the
  product, the voice plays over it, nobody talks on screen. 3 to {BROLL_MAX:.0f} seconds.
Change the type only where the picture should really change. Usually 3 to 6 blocks for a 30-second ad.

FOR EACH BLOCK (in the seller's language, except overlay/cue):
- emotion: the tone in 1-3 words (excited, proud, surprised, convincing, urgent...).
- action: ONE clear physical action that fits the meaning and the moment it happens, e.g.
  "points down at his baggy pants and pinches the fabric when he says the price". At most two actions.
  For broll: the camera move and the subject's small motion (slow push-in, slow pan across the fabric, he turns
  slightly to show the cut). Avoid hands handling small objects, readable text, fast spins.
- pose (talking blocks): the FIRST frame of the block, as a photo description, so the action can start from it: what
  the person is doing, where the hands are, facing the camera or not, plus the product details visible. Same person,
  same place, same clothes in every block. Leave it "" for broll: use product and details instead.
- product (broll blocks): which product from the attached photos this block shows, with its photo number, e.g.
  "photo 2: the black baggy pants".
- details (broll blocks): 1 to 3 precise, visible details of that product THAT MATCH WHAT THESE WORDS SAY, one for
  every 5 seconds of the block, each written as what the camera sees up close. The words talk about the material: the
  fabric, a hand pinching it. About comfort or fit: the waistband, the cut on the body. About a stripe, a pocket, a
  logo: that exact part. About the price of a set: the whole outfit worn, from the shoulders to the shoes. E.g.
  "the grey and white piping running down the side of the pants". The camera frames the detail tightly; the face is
  out of the frame.
- shot: "medium" (waist up, hands visible), "full" (head to shoes) or "close" (face and shoulders, or a product
  detail). Two talking blocks in a row never have the same shot.
- camera: one of {", ".join(CAMERAS)}. Vary it across the ad; product shots usually "slow orbit", "slow pan" or
  "slow push-in"; talking blocks "static", "slow push-in" or "handheld".
- setting: where in the place this block happens, a few words (e.g. "by the shop window", "walking past a blue
  door"). Same place as the sheet, a different spot is fine.
- overlay: a short on-screen label in Latin letters/numbers, ONLY for a price, the offer or the final call to action
  (e.g. "BAGGY 49 DT", "131 DT → 99 DT", "Commandi tawa"), else "". Keep the screen clean: at most 3 labels in the
  whole ad, never on two blocks in a row; most blocks have none.
- subtitles: true or false. Subtitles help people watching without sound, so talking blocks usually keep them;
  turn them off on a block that already shows a label, and on product shots where the picture should speak.
- cue: the exact word from the block where the overlay should appear (e.g. the price number), else "".

ALSO, ONE SHEET FOR THE WHOLE AD (in the seller's language), the same in every scene so nothing drifts:
- wardrobe: exactly what the person wears in every scene, from the product photos: each item, colour, cut, details
  (e.g. "black compression t-shirt with grey piping, loose black baggy pants, white sneakers").
- place: ONE location for the whole ad that fits the product and Tunisia (e.g. "a sunny street in La Marsa with
  white walls and blue doors").
- ambience: the sound of that place, one of: street, market, shop, cafe, gym, home, beach, none.
AND THE AD'S STORY (in the seller's language): one or two sentences on who is in it, what they show and the offer.

Return ONLY valid JSON, no markdown:
{{"story": "...", "sheet": {{"wardrobe": "...", "place": "...", "ambience": "street"}},
 "blocks": [{{"first": 0, "last": 14, "type": "talking", "emotion": "...", "action": "...",
  "pose": "...", "shot": "medium", "camera": "static", "setting": "...", "overlay": "", "cue": "",
  "subtitles": true}},
  {{"first": 15, "last": 24, "type": "broll", "emotion": "...", "action": "slow push-in...", "pose": "",
  "product": "photo 2: ...", "details": ["..."], "shot": "close", "camera": "slow push-in", "setting": "...",
  "overlay": "", "cue": "", "subtitles": false}}]}}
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


def detail_prompt(detail: str, product: str = "") -> str:
    """A product shot's detail, as the Product card shows it: one precise detail of one product ("the grey and white
    piping running down the side of the pants (photo 2: the black baggy pants)"). The prompt builder frames it as a
    close-up."""
    detail = re.sub(r"^(a\s+)?close-?up( shot)?( of)?\s+", "", (detail or "").strip(), flags=re.I).rstrip(". ")
    if not detail:
        return ""
    product = (product or "").strip().rstrip(". ")
    photo, _, name = product.partition(":") if ":" in product else ("", "", product)
    if not product:
        tail = ""
    elif name.strip().lower() in detail.lower():       # the detail already names it: only say which photo
        tail = f" ({photo.strip()})" if photo.strip() else ""
    else:
        tail = f" ({product})"
    return f"{detail}{tail}"


def _clean(s, n: int) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


SHEET_KEYS = ("wardrobe", "place", "light")


def clean_sheet(sheet) -> dict:
    sheet = sheet if isinstance(sheet, dict) else {}
    out = {k: _clean(sheet.get(k), 300) for k in SHEET_KEYS}
    amb = _clean(sheet.get("ambience"), 20).lower()
    out["ambience"] = amb if amb in prompts.AMBIENCE or amb == "none" else ""
    return out


def to_script(ws: list[str], blocks: list[dict], sheet: dict | None = None, story: str = "") -> dict:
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
        parts = script_writer._cut_long(text, top)
        cue = _clean(b.get("cue"), 60)
        cue_part = next((k for k, p in enumerate(parts) if cue and cue.lower() in p.lower()), 0)
        details = [d for d in (_clean(x, 300) for x in (b.get("details") or [] if isinstance(b.get("details"), list)
                                                          else [b.get("details")])) if d]
        product = _clean(b.get("product"), 200)
        for k, part in enumerate(parts):
            shot = b.get("shot") if b.get("shot") in SHOTS else ""
            lines.append({"text": script_writer._clean_end(part)})
            if kind == "broll" and details:        # each part of a product block shows its own detail
                image = detail_prompt(details[min(k, len(details) - 1)], product)
            else:
                image = _clean(b.get("pose"), 2000) if k == 0 else ""
            scenes.append({
                "type": kind, "line": len(lines) - 1,
                "image_prompt": image,
                "motion_prompt": _clean(b.get("action"), 1000),
                "overlay": _clean(b.get("overlay"), 120) if k == cue_part else "",
                "cue": cue if k == cue_part else "",
                "meaning": _clean(b.get("meaning"), 500), "emotion": _clean(b.get("emotion"), 60),
                "shot": shot, "duration": 3,
                "camera": b.get("camera") if b.get("camera") in CAMERAS else "",
                "subtitles": b.get("subtitles") is not False,
                "setting": _clean(b.get("setting"), 200),
            })
    # the hook and the call to action are said to the camera
    for j in (0, len(scenes) - 1):
        if scenes[j]["type"] != "talking":
            scenes[j]["type"] = "talking"
    _vary_shots(scenes)
    _few_labels(scenes)
    secs = sum(script_writer.seconds(l["text"]) for l in lines)
    return {"actor_prompt": "", "sheet": clean_sheet(sheet), "lines": lines, "scenes": scenes,
            "seconds": round(secs, 1), "story": _clean(story, 600)}


def _join(a: str, b: str, sep: str) -> str:
    a, b = (a or "").strip().rstrip("."), (b or "").strip()
    return f"{a}{sep}{b}" if a and b else a or b


def merge_talking(ws: list[str], spans: list[tuple]) -> list[tuple]:
    """Talking blocks that follow each other become one block (one lip-sync clip for the whole passage),
    as long as it stays within TALKING_MAX. The merged block starts from the first one's pose and framing;
    its actions are done one after the other."""
    out: list[tuple] = []
    for a, z, b in spans:
        if out:
            pa, pz, pb = out[-1]
            both = pb.get("type") == "talking" and b.get("type") == "talking"
            if both and script_writer.seconds(" ".join(ws[pa:z + 1])) <= TALKING_MAX:
                m = {**pb}
                m["action"] = _join(pb.get("action"), b.get("action"), ", then ")
                m["meaning"] = _join(pb.get("meaning"), b.get("meaning"), " ")
                if not (pb.get("overlay") or "").strip() and (b.get("overlay") or "").strip():
                    m["overlay"], m["cue"] = b.get("overlay"), b.get("cue")
                out[-1] = (pa, z, m)
                continue
        out.append((a, z, b))
    return out


MAX_LABELS = 3


def _few_labels(scenes: list[dict]) -> None:
    """A clean screen: at most MAX_LABELS labels, never on two scenes in a row. Prices are kept first,
    then the last label (the call to action)."""
    have = [j for j, s in enumerate(scenes) if s["overlay"]]
    prices = [j for j in have if re.search(r"\d", scenes[j]["overlay"])]
    order = prices + [j for j in reversed(have) if j not in prices]
    keep: list[int] = []
    for j in order:
        if len(keep) < MAX_LABELS and j - 1 not in keep and j + 1 not in keep:
            keep.append(j)
    for j in have:
        if j not in keep:
            scenes[j]["overlay"], scenes[j]["cue"] = "", ""


def _vary_shots(scenes: list[dict]) -> None:
    """Two talking blocks in a row with the same framing look like a jump, not an edit."""
    prev, last = None, None        # the talking block just before / the last talking block at all
    for s in scenes:
        if s["type"] != "talking":
            prev = None
            continue
        if not s["shot"]:                          # no framing given: alternate, even across product shots
            s["shot"] = "full" if last == "medium" else "medium"
        elif s["shot"] == prev:
            s["shot"] = next(x for x in ("medium", "full", "close") if x != prev)
        prev = last = s["shot"]


def _mock_blocks(ws: list[str]) -> list[dict]:
    """Test mode: the free cutter's lines, directed with our default acting."""
    sc = script_writer.split_text(" ".join(ws), "long")
    blocks, at = [], 0
    for i, line in enumerate(sc["lines"]):
        k = len(line["text"].split())
        s = sc["scenes"][i]
        pos = "first" if i == 0 else "last" if i == len(sc["lines"]) - 1 else "middle"
        price = re.search(r"\d+", s["overlay"] or "")
        blocks.append({"first": at, "last": at + k - 1, "type": s["type"], "meaning": "", "emotion": "",
                       "action": prompts.ACTING[pos] if s["type"] == "talking" else "", "pose": "",
                       # a product shot always says which product and which detail (here, a stand-in for the AI's)
                       "product": "photo 1" if s["type"] == "broll" else "",
                       "details": [f"the detail of the product these words describe: {line['text']}"]
                       if s["type"] == "broll" else [],
                       "shot": "", "overlay": s["overlay"], "cue": price.group(0) if price else "",
                       "subtitles": s["type"] == "talking" or not s["overlay"]})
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
               f"Write the directions, the sheet and the story in {LANGUAGES.get(lang, LANGUAGES['fr'])}.")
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
    return to_script(ws, blocks, got.get("sheet"), str(got.get("story") or ""))
