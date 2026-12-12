"""Names and tags for the actors and places a person keeps, so a gallery of pictures means something
("Amine · man · about 30 · casual") and can be filtered. Written once by the text AI from the picture and its
description (about a cent), then editable. In test mode, worked out from the description."""
import json
import logging
import re

from ..infrastructure import config
from ..repositories import actors as actor_repo
from ..repositories import places as place_repo
from . import background, costs, llm

log = logging.getLogger("choufly.naming")

_MEN = ["Amine", "Youssef", "Mehdi", "Skander", "Aziz", "Hamza", "Karim", "Walid"]
_WOMEN = ["Sarra", "Yasmine", "Ines", "Amira", "Nour", "Rania", "Mariem", "Lina"]
_WOMAN = re.compile(r"\b(woman|women|female|girl|lady|femme|fille|امرأة|بنت)\b", re.I)
_OUTDOOR = re.compile(r"\b(street|road|beach|park|terrace|medina|market|garden|outside|outdoor|rue|plage|souk)\b", re.I)

ACTOR_ASK = """You name actors for a video-ad app. Look at the actor's picture and its description.
Return ONLY JSON: {"name": "a common Tunisian first name that fits", "gender": "man" or "woman",
"tags": ["about 30", "casual", "smiling"], "look": "..."} with 2 or 3 tags, each 1-3 plain words (age, style, look),
and "look": one short English sentence describing the person for an image model (gender, age, build, skin, hair,
beard), not the clothes, e.g. "Tunisian man, about 30, slim, light beard, short curly dark hair"."""
PLACE_ASK = """You name filming places for a video-ad app. Look at the picture and its description.
Return ONLY JSON: {"name": "a short name of 2-4 words", "tags": ["outdoor", "street", "sunny"]}
with 2 or 3 tags: first "outdoor" or "indoor", then the kind of place and the mood."""


def clean_tags(tags) -> str:
    if isinstance(tags, str):
        tags = tags.split(",")
    out = [re.sub(r"\s+", " ", str(t)).strip().lower()[:30] for t in (tags or [])]
    return ", ".join([t for t in out if t][:4])


def tags_list(s: str) -> list[str]:
    return [t.strip() for t in (s or "").split(",") if t.strip()]


def _guess_actor(desc: str, n: int) -> dict:
    woman = bool(_WOMAN.search(desc or ""))
    age = re.search(r"\b(1[8-9]|[2-6]\d)\b", desc or "")
    tags = [f"about {age.group(1)}"] if age else []
    tags += [w for w in ("casual", "sporty", "elegant", "smiling", "beard", "curly hair") if w in (desc or "").lower()][:2]
    return {"name": (_WOMEN if woman else _MEN)[n % 8], "gender": "woman" if woman else "man", "tags": tags}


def _guess_place(desc: str) -> dict:
    text = re.sub(r"^(a|an|the)\s+", "", (desc or "").strip(), flags=re.I)
    text = re.split(r"\s+(?:in|at|with|near|on|by|of)\s+|,", text, maxsplit=1)[0]
    name = " ".join(text.split()[:4]).strip(" ,.") or "Place"
    return {"name": name[:1].upper() + name[1:], "tags": ["outdoor" if _OUTDOOR.search(desc or "") else "indoor"]}


async def _ask(pid: str, system: str, desc: str, picture) -> dict:
    answer, usage, rid = await llm.achat(system, f"Description: {desc or '(none)'}", [picture], max_tokens=200)
    await background.to_thread(costs.llm_call, pid, "names", usage, rid)
    m = re.search(r"\{.*\}", answer, re.S)
    return json.loads(m.group(0)) if m else {}


async def name_actor(pid: str, actor_id: int, picture) -> None:
    """Names a kept actor (never fails the step it follows: a guess is kept if the AI can't answer).
    Runs on the job loop: it waits for the text AI with `await`."""
    a = await background.to_thread(actor_repo.get, actor_id)
    if not a or a.get("name"):
        return
    got = _guess_actor(a["prompt"], actor_id)
    if not config.MOCK_MODE and config.OPENROUTER_API_KEY:
        try:
            got = {**got, **await _ask(pid, ACTOR_ASK, a["prompt"], picture)}
        except Exception:  # noqa: BLE001
            log.warning("actor not named by the AI actor=%s", actor_id, exc_info=True)
    gender = got.get("gender") if got.get("gender") in ("man", "woman") else ""
    look = re.sub(r"\s+", " ", str(got.get("look") or "")).strip()[:300]      # the prompts' "Character" line (#49)
    await background.to_thread(actor_repo.update, actor_id, name=str(got.get("name") or "")[:80],
                               tags=clean_tags(got.get("tags")), gender=gender, description=look)


async def name_place(pid: str, place_id: int, picture) -> None:
    p = await background.to_thread(place_repo.get, place_id)
    if not p or p.get("name"):
        return
    got = _guess_place(p["description"])
    if not config.MOCK_MODE and config.OPENROUTER_API_KEY:
        try:
            got = {**got, **await _ask(pid, PLACE_ASK, p["description"], picture)}
        except Exception:  # noqa: BLE001
            log.warning("place not named by the AI place=%s", place_id, exc_info=True)
    await background.to_thread(place_repo.update, place_id, name=str(got.get("name") or "")[:80],
                               tags=clean_tags(got.get("tags")))
