# Errors, logs and troubleshooting

What people see when something fails, what we see, and fixes for common problems.

[← Back to the README](../README.md)

## Errors and logs

**What people see.** The server never sends a raw error, a traceback or a provider's message to the browser. Every
error is a short code with a few values:

```json
{"detail": "provider_quota", "params": {"service": "fal.ai"}, "ref": "3f9a1c2e"}
```

The UI turns the code into a sentence in the person's language (`err_<code>` in `frontend/src/lib/texts.ts`), for
example *"Crédit épuisé chez fal.ai. Rechargez votre compte, puis réessayez. (réf. 3f9a1c2e)"*. A failed generation
step stores the same kind of value in the ad, so it's shown the same way.

- **Expected problems** (an empty line, a missing key, no credit left) are an `AppError` raised in `services/` with a
  code (`services/errors.py`). `presentation/errors.py` picks the HTTP status.
- **Clients never see problems on our side.** No credit at a provider, a refused key, a missing setting, a provider
  that is down: sellers only see *"Le service est momentanément indisponible… Aucun crédit n'a été utilisé."* (code
  `service_busy`), with the ref. Content a provider refused becomes `request_refused`. No provider names, and no
  costs (`for_client()` in `services/errors.py`). **Admins** (`ADMIN_EMAILS`) see the real code everywhere, and
  problems only we can fix show as a **red alert on /admin** (kept in memory for 24 h; the logs keep everything).
- **Provider failures** (fal.ai, ElevenLabs, OpenRouter) go through `provider_error()`. "No credit" is only recognised
  from clear statements (HTTP 402, "exhausted balance", "insufficient balance"…), never from a stray word. It
  recognises no credit, a bad key, too many requests, a refused request and the service being down. It logs the
  provider's raw answer and returns a clean code.
- **Bugs** become `unexpected`, with a `ref`.

**Finding a problem from a reference.** When someone sends you "réf. 3f9a1c2e", search the logs for it:
`grep 3f9a1c2e backend/data/logs/chouflyad.log`. The line has the full detail and, for a bug, the traceback.

**The logs.** They go to the console and to `backend/data/logs/chouflyad.log`, which rotates through 5 files of 5 MB.
Every line carries the request id and the user id:

```
2026-11-28 15:21:58 WARNING choufly.jobs [req=42e277e34b8c user=1] job failed job=actor ad=… code=missing_key ref=…
```

- `LOG_LEVEL=DEBUG` also shows routine page loads and the UI's polling. INFO keeps changes, refusals and failures.
- `LOG_FORMAT=json` writes one JSON object per line, for log tools.
- `LOG_FILE=` (empty) logs to the console only, which is what you want in Docker.
- Logs never contain passwords, API keys, cookies or request bodies.

## Troubleshooting

| Problem | Fix |
|---|---|
| Every page sends me back to the login | Log in again. If it keeps happening, check that `SECRET_KEY` in `.env` didn't change (changing it logs everyone out). |
| `ffmpeg` pill is red | FFmpeg not installed or not in PATH. Reinstall and reopen the terminal. |
| Microphone does not work | Use the app at `http://localhost:5173` (browsers only allow the mic on localhost/https) and allow the mic. Or upload an audio file instead. |
| "FAL_KEY is missing" / red pills | Check `.env` spelling, no spaces around `=`, then restart. |
| A fal.ai model error like "not found" or "unexpected field" | The model ID or its settings changed. Check the model page on fal.ai and update `FAL_*_MODEL` / `FAL_*_EXTRA` in `.env`. |
| Lip sync error about length | A line is over 30 s. Split it into two lines. |
| Arabic letters look wrong on the video | Set `FONT_PATH` in `.env` to a font with Arabic (e.g. `C:/Windows/Fonts/arialbd.ttf`). |
