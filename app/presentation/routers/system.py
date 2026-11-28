"""App status for the UI: mode, which keys are set, available voices."""
from fastapi import APIRouter, Depends, HTTPException

from ...infrastructure import config
from ..deps import current_user
from ...services import generators, media

router = APIRouter(prefix="/api", tags=["system"], dependencies=[Depends(current_user)])


@router.get("/config")
def get_config():
    return {
        "mock": config.MOCK_MODE,
        "ffmpeg": media.check_ffmpeg(),
        "keys": {"anthropic": bool(config.ANTHROPIC_API_KEY), "elevenlabs": bool(config.ELEVENLABS_API_KEY),
                 "fal": bool(config.FAL_KEY)},
        "default_voice": config.ELEVENLABS_VOICE_ID,
        "usd_to_tnd": config.USD_TO_TND,
        "cost_image": config.COST["image"],
    }


@router.get("/voices")
def voices():
    try:
        return generators.list_voices()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Could not load voices: {e}")
