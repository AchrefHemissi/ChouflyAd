# Costs and credits

How every provider call is priced and logged, and how credits meter the steps.

[← Back to the README](../README.md)

## Costs and credits

### What each ad costs

Every call to a paid AI provider writes one line in the `usage_events` table **the moment it finishes**: who it was
for (the ad's owner), the ad, the step, the provider and model, the provider's **request id**, the units it billed and
the cost.

```
cost = units the provider billed  ×  its price per unit
```

| Provider | Units | Price per unit |
|---|---|---|
| fal.ai (images, talking clips, product shots) | images returned, or seconds of video **measured from the returned file** | read live from fal's pricing API (refreshed every 6 h; a change is logged) |
| ElevenLabs (voice) | the credits ElevenLabs reports in its answer, else the seconds of audio sent | `ELEVENLABS_USD_PER_MIN` (its published rate, the same on every plan) |
| OpenRouter (scene planning) | the cost OpenRouter reports in its answer (else its tokens) | `LLM_USD_PER_MTOK_IN` / `_OUT`, only as a fallback |

- **Confirmed by fal:** every hour, the server compares its fal lines with fal's own billing records (same request
  id) and keeps fal's exact figure. Lines show *measured*, then *confirmed*. Run it by hand with
  `python -m app.cli confirm-costs`. It needs a fal key with billing read access (the BILLING or FULL preset).
- **In dinars:** `USD_TO_TND` (the exchange rate) plus `BANK_FEE_PCT` (what your bank adds when it pays in dollars).
- **Test mode** writes the same lines with status *test*: nothing is charged, but you see what the ad would have cost.
- Lines are **kept when an ad or an account is deleted**, because the money was spent. Only the link to the user is
  removed.
- **Fixed monthly costs** (ElevenLabs plan, server, domain) are not in this table.

**The cost page:** `/admin` shows it all live, refreshed every 5 seconds: totals, per provider, per user, per ad, and
every call. Only the emails in `ADMIN_EMAILS` can open it, and they get a "Provider costs" link in the account menu.
In a terminal: `python -m app.cli costs --days 30`.

### Credits: a meter for the steps

Users see **credits**, not provider costs. One credit is about $0.02 of provider cost, so the meter follows the
real price of each step. An ad of 25 seconds (3 talking scenes, 2 product shots) is about 235 credits.

| Action | Credits |
|---|---|
| Voice conversion, per started 10 s of recording (max 30 s a line, 2 min a whole take) | 1 |
| One image (actor, place or scene) | 4 |
| Talking clip, its lips redone | 12 per second of voice (HD: 15) |
| Product shot | 18 (5 s) / 35 (10 s) |
| Putting the video together | free |

- **Each step sets its credits aside before it starts.** It keeps them if it succeeds and **gives them back if it
  fails**, for any reason. A redo the user asks for costs credits again. Steps cut by a server restart get their
  credits back at startup.
- If the balance is too low, the step doesn't start, and the user sees how many credits they need and have.
  "Make all images" and "make all clips" check the total first: all or nothing.
- New accounts get a small starting balance (`TRIAL_CREDITS`, 160 by default, one 15-second ad); an ad made with it
  gets a watermark on its video. Credits expire after 12 months, the oldest first.
- Credits are given by hand for now: `python -m app.cli give-pack --email someone@x.com --pack pro`, or the **Give**
  button on `/admin`. See an account's credits with `python -m app.cli credits --email someone@x.com`.
  The amounts are in `backend/app/services/credits.py`.

If you run it only for yourself, give your account plenty of credits. Taking payments is not built: it is up to
whoever hosts it.

### Money we never waste

- One click = one job: a second click on the same thing is refused before any credit is set aside.
- Every fal request id is saved the moment it is sent. If we stop waiting (`FAL_WAIT`), a download fails or the
  server restarts, the next click on the same thing collects that result: fal is never paid twice for it.
- Editing the script keeps every voice, image and clip that still fits (lines matched by their words, scenes by
  what they show). Fixing a typo keeps the voice.
- A recording is converted only when the person presses *Keep and convert*, priced by its length.
- In-progress protection lives in the server process: run **one** app process (one uvicorn worker) until it is moved
  to Redis ([decision 006](decisions/006-scaling-order.md)).

### Trying cheaper lip-sync models

`python -m app.cli compare-lipsync --list you@example.com` lists your ads and their ids. Then
`python -m app.cli compare-lipsync --ad <id>` takes the first talking scene of that ad (its picture and 4–8 s
of its voice), sends it to OmniHuman v1.5 (1080p and 720p), OmniHuman v2, HeyGen Avatar 6, Kling Avatar v2
Pro, Wan 2.7 and the open-source InfiniteTalk (720p) at the same time, and builds `compare/side_by_side.mp4` in the ad's
folder with each model's name and price. It shows the cost and asks before sending anything (about $8 for all
seven; InfiniteTalk costs more on fal than at other hosts, about $0.06/s, which the video also shows).
`--models v2,heygen` tries only some. To switch model afterwards, set `FAL_LIPSYNC_MODEL` (and
`FAL_LIPSYNC_EXTRA`) in `.env`.
