"""The text AI (scenario planning, script writing), through OpenRouter: one API key, any model.

Change the model with LLM_MODEL in .env (e.g. anthropic/claude-sonnet-5, google/gemini-2.5-pro,
openai/gpt-5): the rest of the app doesn't change. OpenRouter reports what each call cost.
"""
import base64
from pathlib import Path

import requests

from ..infrastructure import config
from .errors import AppError, provider_error

URL = "https://openrouter.ai/api/v1/chat/completions"
_MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def image_part(path: Path) -> dict | None:
    """A product photo as a chat message part (skipped if it isn't a picture or is too big)."""
    media = _MEDIA.get(path.suffix.lower())
    if not media or not path.is_file() or path.stat().st_size > 4_500_000:
        return None
    data = base64.b64encode(path.read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{media};base64,{data}"}}


def chat(system: str, text: str, images: list[Path] | None = None, max_tokens: int = 4000) -> tuple[str, dict, str]:
    """One question to the model. Returns (answer text, usage, request id).
    usage: prompt_tokens, completion_tokens and, from OpenRouter, cost (in USD)."""
    if not config.OPENROUTER_API_KEY:
        raise AppError("missing_key", service="OpenRouter", key="OPENROUTER_API_KEY")
    parts = [p for p in (image_part(i) for i in (images or [])) if p]
    parts.append({"type": "text", "text": text})
    body = {"model": config.LLM_MODEL, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": parts}]}
    headers = {"Authorization": f"Bearer {config.OPENROUTER_API_KEY}", "Content-Type": "application/json",
               "X-Title": "chouflyAd"}
    try:
        r = requests.post(URL, json=body, headers=headers, timeout=180)
    except requests.RequestException as e:
        raise provider_error("openrouter", exc=e) from e
    try:
        data = r.json()
    except ValueError:
        data = {}
    err = data.get("error") or ((data.get("choices") or [{}])[0].get("error"))
    if r.status_code >= 400 or err:
        status = (err or {}).get("code") if isinstance((err or {}).get("code"), int) else r.status_code
        raise provider_error("openrouter", status=status, text=str(err or r.text)[:800])
    choice = (data.get("choices") or [{}])[0]
    answer = ((choice.get("message") or {}).get("content")) or ""
    if isinstance(answer, list):                       # some models answer in parts
        answer = "".join(p.get("text", "") for p in answer if isinstance(p, dict))
    return answer, data.get("usage") or {}, data.get("id") or ""
