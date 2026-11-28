"""Writes the Derja ad script + shot list with Claude."""
import base64
import json
import re
from pathlib import Path

from ..infrastructure import config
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
    "actor_prompt": "Photorealistic young Tunisian man, 25, athletic build, short dark fade haircut, light beard, confident friendly expression, natural skin texture, shot on iPhone, natural daylight",
    "lines": [
        {"text": "إذا تحب تكون لابس حاجة موش كيف الناس الكل… ركّز معايا شوية."},
        {"text": "الـbaggy متاع Hares… تحفة فنية بكل معنى الكلمة."},
        {"text": "القماش واقف على البدن، والـbillet de contour بلون gris قريب للأبيض يكسّر اللوك المعتاد."},
        {"text": "والـcompression؟ أحسن tissu، polyamide و lycra، تعطيك push mental للـniveau اللي بعدو."},
        {"text": "تاخو الثلاثة؟ Hares يحسبهملك بـ99 دينار. تاخو زوز؟ بـ79 دينار!"},
        {"text": "الكمية محدودة والعباد هابطة على الپاك… اعمل commande توّا!"},
    ],
    "scenes": [
        {"type": "talking", "line": 0, "image_prompt": "The same man wearing black baggy pants and black short-sleeve compression t-shirt, standing in a sunny street of Tunis medina, white walls and blue doors, medium shot, looking at camera", "motion_prompt": "", "overlay": "", "duration": 3},
        {"type": "broll", "line": None, "image_prompt": "Close-up of legs walking in black baggy pants with light grey curved contour piping, Tunis medina street, golden hour", "motion_prompt": "slow motion tracking shot of the legs walking, fabric flowing", "overlay": "", "duration": 2.5},
        {"type": "talking", "line": 1, "image_prompt": "The same man, full body, black baggy pants with light grey piping, Sidi Bou Said background, natural light", "motion_prompt": "", "overlay": "BAGGY – 49 DT", "duration": 3},
        {"type": "broll", "line": 2, "image_prompt": "Detail of black baggy pants fabric and light grey contour piping, soft studio light", "motion_prompt": "slow orbit around the pants, macro detail", "overlay": "", "duration": 3},
        {"type": "broll", "line": 3, "image_prompt": "The same man in a dark modern gym wearing a black long-sleeve compression shirt, dramatic side light, slight sweat", "motion_prompt": "he does a slow pull-up, camera slowly pushes in", "overlay": "39 DT / 43 DT", "duration": 3},
        {"type": "talking", "line": 4, "image_prompt": "The same man in the full outfit, black baggy and black compression shirt, modern Tunis cafe terrace, smiling at camera", "motion_prompt": "", "overlay": "131 DT → 99 DT", "duration": 3},
        {"type": "talking", "line": 5, "image_prompt": "The same man close to the camera, urban Tunis street at sunset, urgent friendly expression", "motion_prompt": "", "overlay": "Commandi tawa", "duration": 3},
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


def write_script(brand: str, info: str, photos: list[Path]) -> dict:
    if config.MOCK_MODE:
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
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise provider_error("anthropic", text=f"no JSON in answer: {text[:300]}")
    try:
        return validate(json.loads(m.group(0)))
    except (ValueError, AppError) as e:   # bad JSON, or a script that breaks the rules
        raise provider_error("anthropic", text=f"unusable script ({e}): {m.group(0)[:300]}") from e
