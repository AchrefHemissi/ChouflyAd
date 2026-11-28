"""Writes the Derja ad script + shot list with Claude."""
import base64
import json
import re
from pathlib import Path

from ..infrastructure import config
from . import costs
from .errors import AppError, provider_error

SYSTEM = """You write short video ads for Tunisian e-commerce brands, in authentic Tunisian Derja.

LANGUAGE RULES (most important):
- Write every voice line in Tunisian Derja, in Arabic script, exactly as Tunisians speak on TikTok/Instagram.
- Use real Tunisian words: برشا، باهي، توّا، شنوّة، علاش، فمّا، ياسر، برك، ماكش، نحكيلك، تاخو، تحسّ، الفازة.
- Keep French words the way Tunisians use them (commande, livraison, promo, prix, qualité, tissu, coupe, niveau, look),
  written in Latin letters inside the Arabic sentence.
- NEVER use Modern Standard Arabic (سوف، الآن، جدا، هذا المنتج الرائع), Egyptian (أوي، عايز، ازاي) or Levantine (كتير، هلّق، شو).
- Short punchy sentences. Each line max ~14 words (4-6 seconds when spoken). Prices as "49 دينار".
- Reuse the seller's own expressions and selling points when they are good: they know their customers.

AD STRUCTURE:
- Line 1 = a hook in the first 3 seconds (a question or bold claim that stops the scroll).
- Then the products and what makes them special, then the prices/offer (make savings obvious), then urgency + call to action.
- Total spoken length about 30-45 seconds (usually 6-9 lines).

SCENES (shot list for an AI video generator, vertical 9:16):
- type "talking": the actor speaks a line to camera (lip-synced). Use for the hook, the offer and the call to action. Max 4 talking scenes.
- type "broll": product / lifestyle shot. It can carry a voice line as voice-over ("line": index) or have no voice ("line": null, "duration": 2-4).
- Every line index must be used by exactly one scene. Keep scenes in the order they play.
- image_prompt (English): a photorealistic still for this scene. The actor is described once in actor_prompt; in scenes say
  "the same man/woman". Describe which product he wears/holds, place, light, camera framing. Use Tunisian settings
  (Tunis medina, Sidi Bou Said, La Marsa, a modern Tunis gym or café...) when it fits the product.
- motion_prompt (English, broll only): camera and subject motion for a 5-second clip (slow push-in, orbit, slow-motion walk...).
  Avoid hard things for AI video: hands manipulating small objects, readable text, fast spins.
- overlay: short on-screen text in Latin letters / Arabizi / numbers (e.g. "BAGGY – 49 DT", "131 DT → 99 DT", "Commandi tawa"). Empty string if none.

Return ONLY valid JSON, no markdown, with this shape:
{"actor_prompt": "...",
 "lines": [{"text": "..."}],
 "scenes": [{"type": "talking"|"broll", "line": 0|null, "image_prompt": "...", "motion_prompt": "...", "overlay": "...", "duration": 3}]}
"""

MOCK_SCRIPT = {
    "actor_prompt": "",
    "lines": [
        {"text": "إذا تحب تكون لابس حاجة موش كيف الناس الكل… ركّز معايا شوية."},
        {"text": "الـbaggy متاع Hares… تحفة فنية بكل معنى الكلمة."},
        {"text": "القماش واقف على البدن، والـbillet de contour بلون gris قريب للأبيض يكسّر اللوك المعتاد."},
        {"text": "والـcompression؟ أحسن tissu، polyamide و lycra، تعطيك push mental للـniveau اللي بعدو."},
        {"text": "تاخو الثلاثة؟ Hares يحسبهملك بـ99 دينار. تاخو زوز؟ بـ79 دينار!"},
        {"text": "الكمية محدودة والعباد هابطة على الپاك… اعمل commande توّا!"},
    ],
    "scenes": [
        {"type": "talking", "line": 0, "image_prompt": "", "motion_prompt": "", "overlay": "", "duration": 3},
        {"type": "broll", "line": None, "image_prompt": "", "motion_prompt": "", "overlay": "", "duration": 2.5},
        {"type": "talking", "line": 1, "image_prompt": "", "motion_prompt": "", "overlay": "BAGGY – 49 DT", "duration": 3},
        {"type": "broll", "line": 2, "image_prompt": "", "motion_prompt": "", "overlay": "", "duration": 3},
        {"type": "broll", "line": 3, "image_prompt": "", "motion_prompt": "", "overlay": "39 DT / 43 DT", "duration": 3},
        {"type": "talking", "line": 4, "image_prompt": "", "motion_prompt": "", "overlay": "131 DT → 99 DT", "duration": 3},
        {"type": "talking", "line": 5, "image_prompt": "", "motion_prompt": "", "overlay": "Commandi tawa", "duration": 3},
    ],
}


def _image_block(path: Path) -> dict | None:
    ext = path.suffix.lower()
    media = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(ext)
    if not media or path.stat().st_size > 4_500_000:
        return None
    return {"type": "image", "source": {"type": "base64", "media_type": media,
                                         "data": base64.b64encode(path.read_bytes()).decode()}}


def validate(script: dict) -> dict:
    lines = script.get("lines") or []
    scenes = script.get("scenes") or []
    if not lines or not scenes:
        raise AppError("script_empty")
    for i, l in enumerate(lines):
        if not str(l.get("text", "") if isinstance(l, dict) else l).strip():
            raise AppError("line_empty", n=i + 1)
    used = [s.get("line") for s in scenes if s.get("line") is not None]
    for i in range(len(lines)):
        if used.count(i) != 1:
            raise AppError("line_scene_count", n=i + 1, count=used.count(i))
    for s in scenes:
        if s.get("type") not in ("talking", "broll"):
            raise AppError("scene_bad_type")
        if s["type"] == "talking" and s.get("line") is None:
            raise AppError("talking_needs_line")
        if s.get("line") is not None and not (0 <= int(s["line"]) < len(lines)):
            raise AppError("scene_bad_line", n=int(s["line"]) + 1)
    return script


def write_script(brand: str, info: str, photos: list[Path], pid: str) -> dict:
    if config.MOCK_MODE:
        costs.anthropic_call(pid, "script", {"input_tokens": 8000, "output_tokens": 1500})   # what it would cost
        return json.loads(json.dumps(MOCK_SCRIPT))
    if not config.ANTHROPIC_API_KEY:
        raise AppError("missing_key", service="Claude", key="ANTHROPIC_API_KEY")
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    content = [b for b in (_image_block(p) for p in photos[:4]) if b]
    content.append({"type": "text", "text": (
        f"Brand: {brand}\n\nSeller's description of the products, prices and offer "
        f"(may be in Arabizi / Derja / French):\n{info}\n\n"
        "The attached images are the product photos. Write the ad.")})
    try:
        msg = client.messages.create(model=config.CLAUDE_MODEL, max_tokens=4000, system=SYSTEM,
                                     messages=[{"role": "user", "content": content}])
    except anthropic.AnthropicError as e:
        raise provider_error("anthropic", exc=e) from e
    costs.anthropic_call(pid, "script", msg.usage.model_dump(), msg.id)   # the tokens Claude reports
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise provider_error("anthropic", text=f"no JSON in answer: {text[:300]}")
    try:
        return validate(json.loads(m.group(0)))
    except (ValueError, AppError) as e:   # bad JSON, or a script that breaks the rules
        raise provider_error("anthropic", text=f"unusable script ({e}): {m.group(0)[:300]}") from e


# ---------------------------------------------------------------- your own text, cut into scenes
WORDS_PER_SEC = 2.6          # Derja read like an ad, measured on real recordings
# seconds per scene: shorter lines are joined, longer ones cut at a comma.
# "long" = fewer, calmer scenes; 10 s at most, the longest product shot the video model makes.
SIZES = {"short": (2.5, 7.0), "long": (5.0, 10.0)}
LINE_MIN, LINE_MAX = SIZES["short"]
_PRICE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(dt|dinars?|tnd|د\.?ت|دينار)", re.I)


def seconds(text: str) -> float:
    return len(text.split()) / WORDS_PER_SEC


def _tidy(text: str) -> str:
    text = re.sub(r"\s+([,.;:!?؟،])", r"\1", text)          # "49dt ," -> "49dt,"
    text = re.sub(r"([,;:،])(?=\S)", r"\1 ", text)           # ",el" -> ", el"
    text = re.sub(r"\.{2,}", "…", text)
    return re.sub(r"\s+", " ", text).strip()


def _sentences(text: str) -> list[str]:
    """Sentences, each keeping its own . ! ? ; and each new line counted as an end too."""
    parts = re.split(r"(?<=[.!?؟…;])\s+|\n+", text.strip())
    return [_tidy(p) for p in parts if p and p.strip(" .;")]


# where a spoken Derja sentence can be cut when it has no comma: before these little words
_JOINS = r"\s(?=(?:w|wela|walla|khater|siwa|ama|ki|bch|w ki|و|ولا|خاطر|كي|باش)\s)"


def _cut_long(s: str, top: float = LINE_MAX) -> list[str]:
    """A sentence too long for one scene: cut at the comma (else the little joining word, else the
    space) closest to its middle, and again if a half is still too long."""
    if seconds(s) <= top:
        return [s]
    marks = [m.end() for m in re.finditer(r"[,،:]\s", s)] or [m.start() for m in re.finditer(_JOINS, s)] \
        or [m.start() for m in re.finditer(r"\s", s)]
    mid = min(marks, key=lambda k: abs(k - len(s) / 2))
    return _cut_long(s[:mid].strip(), top) + _cut_long(s[mid:].strip(), top)


def _clean_end(line: str) -> str:
    return line.rstrip(" ,;:،")


def _pack(sentences: list[str], low: float = LINE_MIN, top: float = LINE_MAX) -> list[str]:
    """The sentences of one of the person's own lines, kept together while they fit in one scene."""
    out: list[str] = []
    for sen in sentences:
        for p in _cut_long(sen, top):
            if out and seconds(out[-1]) + seconds(p) <= top:
                out[-1] = f"{out[-1]} {p}"
            else:
                out.append(p)
    return out


def _join_short(pieces: list[str], low: float = LINE_MIN, top: float = LINE_MAX) -> list[str]:
    """One pasted paragraph: a short piece joins the one before it while the line stays short enough.
    The first line is the hook: a short punchy one stays alone."""
    lines: list[str] = []
    for p in pieces:
        if lines and not (len(lines) == 1 and seconds(lines[0]) >= 1.5) \
                and (seconds(lines[-1]) < low or seconds(p) < low * 0.6) \
                and seconds(lines[-1]) + seconds(p) <= top:
            lines[-1] = f"{lines[-1]} {p}"
        else:
            lines.append(p)
    return lines


def split_text(text: str, size: str = "short") -> dict:
    """The person's whole ad text -> a script: lines of about 3 to 7 seconds (size "short") or
    5 to 10 seconds (size "long"), one scene each.

    Written on several lines, the person's own line breaks are kept (a line too long for one
    scene is still cut). One pasted paragraph is cut at its sentences and commas.
    Talking scenes open and close the ad, product shots go in between (one in two); a line that
    gives prices shows them on screen. Everything stays editable afterwards."""
    low, top = SIZES.get(size, SIZES["short"])
    blocks = [b for b in (text or "").splitlines() if b.strip(" .;")]
    if len(blocks) > 1:
        lines = [ln for b in blocks for ln in _pack(_sentences(b), low, top)]
    else:
        lines = _join_short([p for s in _sentences(text or "") for p in _cut_long(s, top)], low, top)
    lines = [_clean_end(ln) for ln in lines if ln.strip(" ,;:")]
    if not lines:
        raise AppError("script_empty")
    scenes = []
    for i, ln in enumerate(lines):
        edge = i == 0 or i == len(lines) - 1
        kind = "talking" if edge or i % 2 == 0 else "broll"
        prices = [f"{m.group(1)} DT" for m in _PRICE.finditer(ln)]
        scenes.append({"type": kind, "line": i, "image_prompt": "", "motion_prompt": "",
                       "overlay": " · ".join(dict.fromkeys(prices))[:60], "duration": 3})
    return {"actor_prompt": "", "lines": [{"text": ln} for ln in lines], "scenes": scenes,
            "seconds": round(sum(seconds(ln) for ln in lines), 1)}
