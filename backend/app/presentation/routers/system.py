"""App status for the UI: mode, which keys are set, available voices."""
from fastapi import APIRouter, Depends

from ...infrastructure import config
from ..deps import current_user
from ...services import credits, generators, media

router = APIRouter(prefix="/api", tags=["system"], dependencies=[Depends(current_user)])


@router.get("/config")
def get_config():
    return {
        "mock": config.MOCK_MODE,
        "script_ai": config.SCRIPT_AI,
        "ffmpeg": media.check_ffmpeg(),
        "keys": {"llm": bool(config.OPENROUTER_API_KEY), "elevenlabs": bool(config.ELEVENLABS_API_KEY),
                 "fal": bool(config.FAL_KEY)},
        "default_voice": config.ELEVENLABS_VOICE_ID,
        "chain_product_shots": config.CHAIN_PRODUCT_SHOTS,
        "music": config.MUSIC,
        "subtitles": config.SUBTITLES,
        "usd_to_tnd": config.USD_TO_TND_PAID,
        "cost_image": config.FAL_FALLBACK_PRICES[config.FAL_IMAGE_MODEL][0],
        "quality": config.QUALITY,
        "limits": {"scenes": config.MAX_SCENES, "words_chars": config.MAX_WORDS_CHARS,
                   "scenario_chars": config.MAX_SCENARIO_CHARS, "note_chars": config.MAX_NOTE_CHARS, "about_chars": config.MAX_ABOUT_CHARS,
                   "paste_chars": config.MAX_PASTE_CHARS, "chat_chars": config.MAX_CHAT_CHARS},   # the size caps (#72)
        "credits": {"price": credits.PRICE, "clip": credits.CLIP_PRICE,
                    "talking_min": {q: config.TIERS[q]["lipsync_min"] for q in config.TIERS},
                    "per_ad": credits.CREDITS_PER_AD, "packs": credits.PACKS,
                    "talking_min_secs": config.FAL_LIPSYNC_MIN_SECS, "image_options": config.SCENE_IMAGE_OPTIONS,
                    "actor_options": config.ACTOR_IMAGE_OPTIONS, "place_options": config.PLACE_IMAGE_OPTIONS,
                    "scene_image": config.CREDITS_PER_SCENE_IMAGE},
    }


@router.get("/voices")
def voices():
    return generators.list_voices()   # a provider failure becomes a clean 502 (see presentation/errors.py)
