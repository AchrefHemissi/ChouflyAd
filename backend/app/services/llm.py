"""The text AI (scenario planning, script writing), through OpenRouter: one API key, any model.

Change the model with LLM_MODEL in .env (e.g. anthropic/claude-sonnet-5, google/gemini-2.5-pro,
openai/gpt-5): the rest of the app doesn't change. OpenRouter reports what each call cost.

`schema` (optional) is the form the answer must fill (a JSON Schema): the model can then only answer valid JSON
of that shape ("structured output"). A model that can't do it answers the plain way instead.

`reasoning` (optional): how long a model that thinks does it first: "low", "medium", "high", or "off".

`on_text` (optional) streams the answer: it is called with the answer so far each time a piece arrives (on the
job loop: it must be quick and thread-safe, like putting it in a queue).

`achat` is async: the jobs (script writing, naming) await it on the job loop. `chat` is the same call for code
that is not async (the scenario, planned inside a web request): it waits for `achat` on the job loop.
"""
import base64
import json
from pathlib import Path
from typing import Callable

import httpx

from ..infrastructure import config
from . import background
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


def chat(system: str, text: str, images: list[Path] | None = None, max_tokens: int = 4000,
         model: str | None = None, schema: dict | None = None,
         on_text: Callable[[str], None] | None = None, reasoning: str | None = None) -> tuple[str, dict, str]:
    """`achat`, for code that is not async. Never from the job loop itself: there, `await achat(...)`."""
    return background.run(achat(system, text, images, max_tokens, model, schema, on_text, reasoning))


def _parts(images: list[Path] | None) -> list[dict]:
    return [p for p in (image_part(i) for i in (images or [])) if p]


async def achat(system: str, text: str, images: list[Path] | None = None, max_tokens: int = 4000,
                model: str | None = None, schema: dict | None = None,
                on_text: Callable[[str], None] | None = None, reasoning: str | None = None) -> tuple[str, dict, str]:
    """One question to the model (config.LLM_MODEL unless another is given). Returns (answer text, usage, request id).
    usage: prompt_tokens, completion_tokens and, from OpenRouter, cost (in USD)."""
    if not config.OPENROUTER_API_KEY:
        raise AppError("missing_key", service="OpenRouter", key="OPENROUTER_API_KEY")
    parts = await background.to_thread(_parts, images)       # the photos are read from disk
    parts.append({"type": "text", "text": text})
    body = {"model": model or config.LLM_MODEL, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": parts}]}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}}
        body["provider"] = {"require_parameters": True}       # only where the form is really enforced
    if reasoning in ("low", "medium", "high"):
        body["reasoning"] = {"effort": reasoning}
    elif reasoning == "off":
        body["reasoning"] = {"enabled": False}
    if on_text:
        body["stream"] = True
    return await _send(body, on_text)


async def _send(body: dict, on_text: Callable[[str], None] | None = None) -> tuple[str, dict, str]:
    headers = {"Authorization": f"Bearer {config.OPENROUTER_API_KEY}", "Content-Type": "application/json",
               "X-Title": "chouflyAd"}
    try:
        async with background.limit("openrouter"):
            if on_text:
                async with background.http().stream("POST", URL, json=body, headers=headers, timeout=180) as r:
                    if r.status_code < 400:
                        return await _read_stream(r, on_text)
                    await r.aread()
            else:
                r = await background.http().post(URL, json=body, headers=headers, timeout=180)
    except httpx.HTTPError as e:
        raise provider_error("openrouter", exc=e) from e
    try:
        data = r.json()
    except ValueError:
        data = {}
    err = data.get("error") or ((data.get("choices") or [{}])[0].get("error"))
    if r.status_code >= 400 or err:
        status = (err or {}).get("code") if isinstance((err or {}).get("code"), int) else r.status_code
        if "response_format" in body and status in (400, 404):    # this model can't fill a form: the plain way
            body = {k: v for k, v in body.items() if k not in ("response_format", "provider")}
            return await _send(body, on_text)
        raise provider_error("openrouter", status=status, text=str(err or r.text)[:800])
    choice = (data.get("choices") or [{}])[0]
    answer = ((choice.get("message") or {}).get("content")) or ""
    if isinstance(answer, list):                       # some models answer in parts
        answer = "".join(p.get("text", "") for p in answer if isinstance(p, dict))
    return answer, data.get("usage") or {}, data.get("id") or ""


async def _read_stream(r: httpx.Response, on_text: Callable[[str], None]) -> tuple[str, dict, str]:
    """The answer as it is written (server-sent events: one `data: {...}` line per piece, `data: [DONE]` last)."""
    answer, usage, rid = "", {}, ""
    async for line in r.aiter_lines():
        if not line.startswith("data:"):
            continue                                   # blank lines, ": OPENROUTER PROCESSING" keep-alives
        raw = line[5:].strip()
        if raw == "[DONE]":
            break
        try:
            chunk = json.loads(raw)
        except ValueError:
            continue
        if chunk.get("error"):
            raise provider_error("openrouter", status=r.status_code, text=str(chunk["error"])[:800])
        rid, usage = chunk.get("id") or rid, chunk.get("usage") or usage
        piece = ((chunk.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
        if piece:
            answer += piece
            on_text(answer)
    return answer, usage, rid
