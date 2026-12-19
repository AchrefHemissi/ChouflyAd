<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
    <img alt="chouflyAd: Video ads that talk like your customers" src="docs/assets/banner-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-2D3034?style=flat-square&logo=python&logoColor=4FC1B1&labelColor=1A1C1E">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-backend-2D3034?style=flat-square&logo=fastapi&logoColor=4FC1B1&labelColor=1A1C1E">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-2D3034?style=flat-square&logo=react&logoColor=4FC1B1&labelColor=1A1C1E">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-Vite-2D3034?style=flat-square&logo=typescript&logoColor=4FC1B1&labelColor=1A1C1E">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-database-2D3034?style=flat-square&logo=postgresql&logoColor=4FC1B1&labelColor=1A1C1E">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-compose-2D3034?style=flat-square&logo=docker&logoColor=4FC1B1&labelColor=1A1C1E">
  <img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-2D3034?style=flat-square&labelColor=1A1C1E">
</p>

<p align="center">
  <b>An open-source workflow that turns product photos and a voice in Tunisian Derja into a 9:16 video ad.</b>
</p>

<p align="center">
  <a href="#why-this-exists">Why</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="docs/benchmark.md">Benchmark</a> ·
  <a href="docs/agents.md">Agents</a> ·
  <a href="docs/example-baggy-ad.md">Example</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#real-mode">Real mode</a> ·
  <a href="docs/README.md">Project notes</a>
</p>

---

## Why this exists

Most AI video apps need skills and repeat the same patterns, so every ad looks alike. chouflyAd tries to make a
simple e-commerce ad at the lowest cost and effort, and to keep working as the models change. What it found:

- **No single workflow fits every ad, and the models change every few weeks.** So the models are settings
  (`.env`), prices are read live, and a [model-watch log](docs/benchmark.md) tracks what is new.
- **Tunisian Derja is not covered by the big companies.** The seller's own voice is kept (speech-to-speech), and the
  lips are redrawn on it. The best lip-sync we found uses **two models**: OmniHuman acts, Sync 3 draws the mouth.
- **Video looks plastic** when one prompt does everything. Here one AI role decides each part, like a real shoot
  (Director, Cameraman, Checker, Inspector): see [the agents](docs/agents.md), and a [real run, prompt by prompt](docs/example-baggy-ad.md).
- **Prompting is hard for sellers.** They edit plain-words layers on a timeline; the AI writes the prompts.
- **Cost.** The script is cut into scene kinds, each made by the cheapest model that works (about $4-5 for 25 s).

The whole story, with the models we tried, the numbers and the fixes, is in the **[benchmark](docs/benchmark.md)**.
It is open source (AGPL-3.0) so others can reuse and update the workflow.

## How it works

The seller brings photos and their own voice. The AI makes the actor, the scenes and the video.

1. **Product.** Drop the photos and say what you sell.
2. **Copilot.** A chat asks only what is missing (kind of ad, length, language), then cuts the idea or your text into
   scenes: **talking** scenes (the actor speaks to the camera) and **product shots** (the product, your voice over it).
3. **Layers.** The ad is a timeline: text, video, scenario, actor, place, voice. Edit any layer in plain words; a
   changed scene is marked out of date with the price to redo it.
4. **Voice.** Record each line in the browser; ElevenLabs makes it a pro voice **keeping your Tunisian accent**.
5. **Make.** The crew writes the pictures and video directions, each scene is checked against the product's photos
   before its video is paid, then the lips are redrawn on your voice.
6. **Export.** Everything joined with the voice, on-screen text and optional music. Download the MP4.

Sign-up, ads per user, credits (a step's credits are set aside first and given back if it fails), French / English /
Arabic, and a cost log of every provider call are built in.

### The workflow in one picture

| Scene kind | Made by | About |
|---|---|---|
| Pictures (actor, place, scene) | Nano Banana 3 | $0.08 each |
| Talking clip | OmniHuman (acting), then Sync 3 (lips on your voice) | $0.24-0.29 / s |
| Product shot | Kling 2.5 Turbo | $0.07 / s |
| Voice | ElevenLabs speech-to-speech | $0.12 / min |
| Planning, directing, checking | Claude through OpenRouter | cents per ad |

### Highlights

- **Your voice, your accent.** Speech-to-speech keeps the Tunisian Derja and the energy of the seller.
- **Scenes that look like one shoot.** One actor and place, one light, a camera move per scene.
- **Credits that are fair.** Each step sets its credits aside and gives them back if it fails.
- **Never paid twice.** A result the provider already billed is collected, never ordered again.
- **Libraries.** Actors, places and brands are made once, then reused for free in any ad.
- **Costs in the open.** Every provider call is logged with its request id and checked against fal's bills.

## Example: a real ad, prompt by prompt

<table>
<tr>
<td width="240"><img src="docs/assets/example/hares-baggy-ad.gif" width="216" alt="The Hares Baggy ad, 19 seconds"></td>
<td valign="top">

**Input:** two product photos (black baggy track pants and a compression top) and four lines of the seller's own
Derja voice. No prompt was written by hand.<br>
**Output:** a 19-second 1080×1920 ad, in about 20 minutes, for **$4.40** in provider costs.

What the system did on its own:

- **Product look** read the photos and found three strengths a camera can show (the grey piping, the wide legs, the
  raglan top).
- **A more realistic actor**: the description asks for real skin (pores, uneven tone, no beauty filter). Three
  candidates, one picked.
- **The Director** cast one character for the whole ad and planned every shot, with one gesture on the right words.
- **The Cameraman** wrote the picture and video prompts; **the Checker** and **the Inspector** found nothing to fix
  before the video was paid.
- **OmniHuman** made the acting, **Sync 3** redrew the lips on the seller's voice; **Kling** filmed the product shots.

</td>
</tr>
</table>

Every prompt, each step's cost, and **what was not good** (flat light, stiff talking scenes, a clip paid for longer
than used) are in **[the full walkthrough](docs/example-baggy-ad.md)**.

## Screenshots

Taken in test mode (free, placeholder pictures and sample product photos), so the preview stays black: the real
clips come from the AI providers in real mode.

| | |
|:-:|:-:|
| ![The landing page](docs/assets/screens/landing.png) | ![Copilot asks what is missing, then plans the scenes](docs/assets/screens/copilot-chat.png) |
| **Landing page.** Photos and your voice in, an ad out. | **Copilot.** Asks only what is missing: kind, length, language. |
| ![The timeline editor](docs/assets/screens/timeline-editor.png) | ![A scene's scenario card](docs/assets/screens/scenario-card.png) |
| **The editor.** The ad is a timeline of layers: text, video, scenario, actor, place, voice. Live preview and chat beside it. | **A layer's card.** The seller writes what happens in plain words; the AI writes the prompts when the scene is made. |
| ![Video settings](docs/assets/screens/video-settings.png) | |
| **Video settings.** Kind of ad, length and language, so the AI plans the scenes for them. | |

### Architecture

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#0F1011','primaryTextColor':'#F6F7F2','primaryBorderColor':'#1FC7B0','lineColor':'#1FC7B0','secondaryColor':'#14302C','tertiaryColor':'#F6F7F2','fontFamily':'Readex Pro, Segoe UI, sans-serif'}}}%%
flowchart LR
  B["Browser"] --> N["nginx<br/>pages and /assets"]
  N -- "/api · /files" --> F["FastAPI<br/>API + job loop"]
  F --> D[("PostgreSQL")]
  F --> M[("Media files")]
  F -. "async jobs" .-> P["fal.ai · ElevenLabs<br/>OpenRouter · BytePlus"]
  F -- "ffmpeg" --> V["Final 9:16 video"]
```

Two servers behind one address: **nginx** sends the pages and asks the backend before opening a protected one;
**FastAPI** answers the API and runs the AI steps on an async job loop. Why it is built this way:
[docs/](docs/README.md).

---

## Quick start

On Linux or Mac, with **Python 3.11+**, **Node.js 20+** and **FFmpeg** installed:

```bash
make install    # Python packages (backend/.venv), npm packages, .env from .env.example
make dev        # backend (8000) + frontend (5173) in one terminal; Ctrl+C stops both
```

Open **http://localhost:5173** and click **Créer un compte** to make your account. Use only this address: it passes
the API and the media files on to the backend (port 8000, or set `BACKEND_URL`), so logging in works as on one
server; port 8000 alone answers the API only.

`make` lists every command. The ones you'll use most:

| Command | What it does |
|---|---|
| `make dev` | both servers in one terminal |
| `make mail` | Mailpit, which catches the app's emails (such as "forgot password"): read them at http://localhost:8025 |
| `make check` | all the tests + the frontend build: run it before a pull request |
| `make cli ARGS="list-users"` | the admin commands |
| `make deploy` | on the server: `git pull`, rebuild, restart |
| `make backup` | on the server: the database into `backups/` |

<details>
<summary><b>Without <code>make</code> (Windows, or by hand)</b></summary>

**Windows**
1. Install **Python 3.11+** from python.org (tick *"Add Python to PATH"*).
2. Install **FFmpeg**: open PowerShell and run `winget install Gyan.FFmpeg`, then close and reopen PowerShell.
3. In the `ChouflyAd` folder, open PowerShell and run:
   ```
   copy .env.example .env
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

**Mac**
```
brew install python ffmpeg
cd ChouflyAd
cp .env.example .env
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**Run:** two servers, two terminals. The **backend** (the API, port 8000):
```
cd backend
python run.py
```
The **frontend** (the pages; needs Node.js 20+):
```
cd frontend
npm install        # once, and after pulling changes to package.json
npm run dev
```
Every `python …` command in this README runs from the `backend` folder. `.env` stays in the repository folder, next
to this README. `python run.py` opens http://localhost:5173 for you. Stop each server with `Ctrl+C`.

`npm test` runs the frontend tests, `npm run build` checks the types and builds the production files into
`frontend/dist/`, `npm run preview` serves those built files the way production will.
</details>

<details>
<summary><b>Updating from an older version</b></summary>

Run `make install` (or `pip install -r requirements.txt`) again for new packages, start the app once, then put the
ads you already made under your account (see [Bring the ads you made before](#bring-the-ads-you-made-before-under-your-account)).

If your copy is from before the `backend/` folder, its database and media are still in `data/` and `projects/` at the
repository root. The app keeps using them there (and says so in its log) until you move them, with the server stopped:
`mkdir -p backend/data && mv data/* backend/data/ && mv projects/* backend/projects/ && rmdir data projects`
(on Windows, move what is inside the two folders with Explorer).
</details>

### Test mode (free)

`.env` starts with `MOCK_MODE=1`. No API is called and it costs nothing: you get a sample Hares script, placeholder
images and clips, and your own voice. Use it to learn the flow and check that recording, FFmpeg and the final video
all work.

## Real mode

Get the keys and put them in `.env`:

| Key | Where | Used for |
|---|---|---|
| `OPENROUTER_API_KEY` | openrouter.ai → Keys (add credit) | Planning the scenes from your text. Pick the model with `LLM_MODEL` (default `anthropic/claude-sonnet-5`) |
| `ELEVENLABS_API_KEY` | elevenlabs.io → Profile → API keys (**Starter plan or higher**: the free plan is not licensed for ads) | Voice |
| `ELEVENLABS_VOICE_ID` | optional, you can pick the voice in the app | Default voice |
| `FAL_KEY` | fal.ai → Dashboard → Keys (add credit) | Images, lip sync, product shots |

Then set `MOCK_MODE=0` and restart the backend. The status line under the title on the app's home page turns green
for each key found.

> [!TIP]
> Start with a cheap test. Make 1 talking scene and 1 product shot, check the quality, then do the whole ad.

### Models and cost

Each ad is made in **HD** (delivered in 1080×1920) or **Standard** (720×1280): Standard on the free trial; the
default for new ads is `QUALITY` in `.env`. Change any model in `.env` if fal.ai renames it or you find a better or cheaper one:

| Step | HD | Standard | Approx. price |
|---|---|---|---|
| Actor and scene pictures | `google/nano-banana-3` at 2K (scenes: `…/edit`) | the same | ~$0.08 / image (billed by tokens) |
| Talking clip (lip sync + acting) | `fal-ai/bytedance/omnihuman/v1.5` (1080p, any line length) | `bytedance/omnihuman/v2` | ~$0.16 / s (HD), ~$0.105 / s (Standard); on BytePlus when its keys are set: ~$0.12 and ~$0.07 |
| Its lips, redrawn on the voice | `fal-ai/sync-lipsync/v3` | the same | ~$0.13 / s |
| Product shot | `fal-ai/kling-video/v2.5-turbo/pro/image-to-video` (filmed between two images) | the same | ~$0.07 / s; 5 s or 10 s |
| Voice | ElevenLabs speech-to-speech | the same | ~$0.12 / min, from your plan's credits |
| Scene planning | OpenRouter, `LLM_MODEL` | the same | reported by OpenRouter for each call |

A ~30 s ad with 4 talking scenes is roughly **$3–6** if each shot works first time. Every "Redo" costs again.
The cost box at the bottom of each ad is an **estimate** from the rates in `.env`; compare it with your real fal.ai
and ElevenLabs bills and fix the rates so your numbers are right.

How many calls run at once per provider is `JOB_LIMITS` in `.env` (fal 10, ElevenLabs 3… by default): set it to what
your accounts allow.

---

## Using the app

### Writing your own script

Click **J'écris moi-même**. You get 3 starter lines (hook → product → price + call to action) and matching scenes.
- Type each voice line in Derja, the way you will say it. Keep French words in Latin letters ("اعمل commande توّا").
- **+ Ajouter une phrase** adds a line with its own talking scene. Under **Scènes et acteur**, change a scene to
  **Plan produit** to show the product while your voice plays.
- Image prompts are in English and describe each scene ("The same man wearing the baggy pants, Sidi Bou Said,
  sunset"). Leave the defaults if you are not sure.
- Click **Enregistrer et continuer** to go to the Voice step.

### Tips for good results

- **Voice:** quiet room (a closet full of clothes is perfect), phone/mic ~20 cm away, read like a real ad with energy.
  The actor's face and body follow the energy of your voice: a flat reading gives a flat actor.
- **Paste your whole text** in the Script step and press *Let's plan the scenes* (2 credits). The AI
  understands the Derja and cuts it into **scenes**: consecutive talking sentences stay in one lip-sync clip (up to
  ~12 s), product details become product shots with the voice over them (no lip-sync, cheaper). Your words never
  change. Then shape the flow on the scene cards: edit the words, switch a scene between *To the camera* and
  *Product shot*, move, split, merge, add or delete scenes, set the on-screen text.
  How each scene is directed (English meaning, tone, gesture, pose, framing) is not shown to customers;
  admins see it under *Direction (admin)* on each card.
- **My actors, My places, My brands** (left menu): make actors (3 faces to choose from, or a real person's photo
  with their consent), filming places (3 to choose from) and brands (name, description, logo) once, outside any ad.
  In an ad, each is one click and free: the Actor step lists your actors and places, the Product step your brands.
- **Brands:** on the Product step, save a brand once (name, what it sells and its tone, logo) and pick it in any ad.
  The scenario reads its description; the end card shows its logo.
- **Choices made once per ad:** the actor's face (3 to choose from) and the place (3 to choose from, Actor step).
  Every scene picture is made from them, so each scene gets one picture.
- **What makes the scenes look like one shoot** (the workflow Higgsfield recommends, built in):
  - one **character and place sheet** (exact clothes, one place, one light) is pasted into every image and video prompt;
  - each scene gets a **camera move** and an exact spot from the scenario;
  - pick a **kind of ad** (Try-on, Review, Unboxing, Offer) before planning: the scenario follows that structure;
  - each scene gets **3 starting pictures** (`SCENE_IMAGE_OPTIONS`): pick the best one before paying for its video;
  - a product shot right after a talking scene is made **from the last frame of that video** (`CHAIN_PRODUCT_SHOTS`),
    so its picture comes by itself once that video is ready;
  - a soft **sound of the place** (street, shop, café…) plays under the voice (switch on the Video step).
- **Choose the voice by ear:** the Voice step lists every voice with its free ElevenLabs sample (▶). Listening costs
  nothing. Recording is free too: a take is converted (and paid) only when you press *Keep and convert*.
- **Record block by block.** Same place, same phone distance, same energy: press *Hear the end of the block before*
  to continue in the same tone, and move your hands while you speak. When the video is put together every block is
  brought to the same loudness, with a tiny fade and a short breath between blocks, so it sounds like one recording.
  Confident readers can still record everything in one take (cut at the pauses).
  Aim for 25–35 s in total: longer ads cost more credits and lose viewers.
- **Product photos:** clear, front view, plain background. The image model copies them, so check every scene image
  against the real product (cut, seams, piping) before making its clip.
- **Actor:** regenerate until you like the face *before* making scenes. Changing the actor later means redoing the scenes.
- **On-screen text** works best in Latin letters / numbers ("131 DT → 99 DT", "Commandi tawa").
  For full Derja captions, add them in CapCut after downloading.
- **Music:** only use music you have the right to use in ads. Music runs under the whole ad, which is a big part
  of what makes the scenes feel like one video. Put a track you have the rights to at
  `backend/assets/music/default.mp3` (or set `DEFAULT_MUSIC` in `.env`): every ad without its own music uses it.
- **Actor library:** a face is made (and paid) once, then reused for free in any ad. The first actor made from the
  default description becomes the shared default actor for every account; actors someone describes are kept in
  their own library (private). Pick one in the Actor step, or describe a new one.
- **One place for the whole ad:** the first talking scene sets the place, the light and the clothes. *Make all
  images* makes it first, then every other scene from it. The other talking scenes reuse its picture (free), so
  the actor is the same at every cut; give a talking scene its own "What we see" to change that.
- **The edit:** clean cuts (no fades, `SCENE_FADE`), talking scenes alternate wide and close-up with a slow
  push-in, product shots up to 7 s use a 5-second clip played a little slower. Derja subtitles from your text,
  prices placed where they never cover the face (the app finds the face in each scene), and an end card (brand,
  last price, *Commandi tawa*). Subtitles and end card can be switched off in the Video step; changing them is free
  (make the video again).
- **Before posting:** have a Tunisian listen, and tick the *AI-generated* label on Meta/TikTok.

---

## Data and privacy

### Where things are saved

| What | Where | Notes |
|---|---|---|
| Accounts, and every ad's progress (script, scenes, statuses, costs) | the database: `backend/data/chouflyad.db` (SQLite) on your computer, PostgreSQL on a server | the schema is created and upgraded automatically at startup (Alembic migrations) |
| Photos, recordings, AI voices, images, clips, final videos | `backend/projects/<ad id>/` (the media folder, `MEDIA_DIR`) | the database stores only the paths |

Back up **both** together. To delete an ad, hover over its card in the app and click the ✕: its database row and
media folder are removed, and this can't be undone.

If the server stops while something is generating, that step is marked **"Interrupted, try again"** at the next start.

### Bring the ads you made before under your account

Ads made with an older version (before this storage) are only folders with a `project.json`. Import them once:

```bash
python -m app.cli import-legacy --email you@example.com      # or: make cli ARGS="import-legacy --email you@example.com"
```

- If you already had an account with that email, it keeps the **same password**. If not, the command creates the
  account and asks for a password.
- Every old ad goes under that email. Running it again skips ads already imported. The old `project.json` files stay
  as a backup.

Other admin commands: `python -m app.cli list-users`, `create-user --email …`, `reset-password --email …`.

### Users' data and privacy

- **Consent:** sign-up requires accepting the terms and privacy policy; the first recording asks the user to confirm
  the voice is theirs (or that they have written permission). Both are saved with a date. The server refuses
  recordings without it. Accounts created before this (or with `create-user` / `import-legacy`) are asked to accept
  the terms once when they open the app.
- **Download my data:** account menu › *Mon compte* › *Télécharger mes données*: a zip with the account, each ad's
  progress and all its files.
- **Delete my account:** same window; needs the password, removes the account, every ad and every file from your
  server. Copies already sent to fal.ai / ElevenLabs / Anthropic follow those companies' own retention rules.
- **Legal pages:** `/privacy` and `/terms`, in French, English and Arabic. They are **drafts**: fill in every
  highlighted `[à compléter]` (legal name, address, contact email, host, retention times, prices…), remove the red
  "provisional" note, and have a Tunisian lawyer review them before opening to the public (Organic Law 2004-63, INPDP).
- **Logs** contain IP addresses; the Docker setup keeps at most 3 × 10 MB of app logs.

---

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
  to Redis ([decision 006](docs/decisions/006-scaling-order.md)).

### Trying cheaper lip-sync models

`python -m app.cli compare-lipsync --list you@example.com` lists your ads and their ids. Then
`python -m app.cli compare-lipsync --ad <id>` takes the first talking scene of that ad (its picture and 4–8 s
of its voice), sends it to OmniHuman v1.5 (1080p and 720p), OmniHuman v2, HeyGen Avatar 6, Kling Avatar v2
Pro, Wan 2.7 and the open-source InfiniteTalk (720p) at the same time, and builds `compare/side_by_side.mp4` in the ad's
folder with each model's name and price. It shows the cost and asks before sending anything (about $8 for all
seven; InfiniteTalk costs more on fal than at other hosts, about $0.06/s, which the video also shows).
`--models v2,heygen` tries only some. To switch model afterwards, set `FAL_LIPSYNC_MODEL` (and
`FAL_LIPSYNC_EXTRA`) in `.env`.

---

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

## Rules

> [!IMPORTANT]
> - Only clone or convert voices you have **written permission** to use.
> - Don't use real people's faces without permission. The AI actor is generated.
> - Label AI ads as AI-generated where platforms require it.

---

## For developers

Why it is built this way, the decisions we made and the technical ideas behind them: **[docs/](docs/README.md)**.

```
backend/     FastAPI: the API, background jobs, video assembly (Python). Paths below are inside this folder.
frontend/    React + Vite: the pages (TypeScript). In production nginx serves the built files and passes
             /api, /files and /healthz on to the backend (frontend/Dockerfile).
deploy/      the server's settings: nginx/ (the front door: pages, rate limits, the visitor's real address)
docs/        decisions, concepts and the roadmap
.env         settings for both, next to this README
Makefile     the short commands (make help)
docker-compose.yml   deployment: db, backend, frontend
```

The backend is one web server (FastAPI) serving the API, organized in **layers**. Each layer only calls the one
below it:

```
app/main.py, app/cli.py          entry points: wire the layers together (web server, admin commands)
     ↓
app/presentation/                routes, request schemas, permissions, CLI: read input, call services
     ↓
app/services/                    business rules: accounts, ads, consent, AI steps, video
     ↓
app/repositories/                the only code that touches the database, the media folder, old files
     ↓
app/infrastructure/              settings, database connection and tables, password hashing
```

`tests/test_architecture.py` **fails if a file breaks these rules**: a file outside the layer folders, a router
importing the database, a service importing FastAPI, infrastructure importing a service, and so on. If it fails, move
the code to the right layer instead of loosening the rule.

<details>
<summary><b>Every backend file</b></summary>

```
app/
  main.py              entry point: builds the web app (migrations + recovery at startup, session, headers, routers)
  cli.py               entry point: python -m app.cli … (updates the database, then runs the command)

  presentation/        HTTP and command line
    routers/             one file per area
      auth.py              /api/auth/signup, login, logout, me; gate/<page> (asked by nginx before a page)
      account.py           /api/account: consent, download my data, delete my account
      projects.py          /api/projects/...  (the 6 steps; also receives uploaded files)
      files.py             /files/<ad>/...  (media, owner only)
      system.py            /api/config, /api/voices
      health.py            /healthz
    schemas.py           validated request bodies
    deps.py              "who is logged in", "may they open this ad"
    cli.py               the admin commands (import-legacy, create-user, reset-password, list-users)

  services/            business logic (no SQL, no HTTP)
    accounts.py          sign-up, log-in, consent, export zip, delete account
    projects.py          an ad's life cycle and progress rules (script, photos, recordings, costs, recovery)
    jobs.py              runs the slow steps in the background (credits, statuses, "already running")
    background.py        the job loop: jobs wait for the AI providers together (async), limits per provider
    scenario.py          the text AI plans the person's text into scenes (borders, type, label, direction)
    llm.py               the text AI, through OpenRouter (any model)
    script_writer.py     the free cutter, and the old 'AI writes the script' option
    generators.py        ElevenLabs voice, fal.ai images / lip sync / b-roll (or test-mode fakes)
    assemble.py          FFmpeg: final 9:16 video
    media.py             FFmpeg helpers, placeholder media
    legacy.py            importing data from older versions
    health.py            is the app able to work

  repositories/        data access (returns plain dicts)
    users.py             users table
    projects.py          projects table (state JSON, version, row locking)
    media_files.py       the media folder on disk
    legacy.py            the first database and old project.json files (read-only)
    system.py            database health

  infrastructure/      used by everything above, never imports it
    config.py            every setting, read from .env
    db.py                SQLAlchemy engine/session, migrations runner
    models.py            tables: users, projects
    security.py          password hashing (scrypt) and login throttling

migrations/          database schema versions (Alembic)
assets/music/        the default music track (default.mp3, not in git)
tests/               pytest: architecture rules, accounts, consent, export, deletion, ownership, ads, storage, import
Dockerfile           the backend image (docker-compose.yml)
```
</details>

<details>
<summary><b>Every frontend folder</b></summary>

React + TypeScript, built by Vite. One HTML file per page, at the same URLs as always:

```
index.html  terms.html  privacy.html    /  /terms  /privacy  (static HTML, a little script for the language)
auth.html  app.html  admin.html         /login + /signup,  /app,  /admin  (React)
src/
  lib/                 shared by every page: api.ts (calls to the backend), i18n.ts + texts.ts (French/English/Arabic),
                       toast.ts, types.ts
  components/          shared pieces: dialogs, toasts, the language menu, the glow
  styles/              the CSS: base.css (shared design), landing, auth, app, admin, legal
  pages/               the scripts of the static pages
  auth/  admin/        the /login + /signup and /admin pages
  app/                 /app: main.tsx (start), Layout.tsx (sidebar, top bar), routes.tsx (the #addresses)
    pages/               home, my actors / places / brands, settings
    ad/                  an ad, step by step: store.ts (state), model.ts (rules), AdPage.tsx, Studio.tsx, steps/
    shared/              pieces used by several screens
public/              copied as is (images, display.js)
Dockerfile           the production image: the built pages + nginx (its settings: deploy/nginx/)
```

The code was ported one-to-one from the first frontend (plain HTML/JS, removed after the port); comments like
`(web/js/app.js: renderHome)` name the function it came from, in the git history.
</details>

**Where to put new code:** a new URL goes in `presentation/routers/`; what it decides goes in `services/`; how it's
stored goes in `repositories/` (plus a change in `infrastructure/models.py` and a migration if a table changes).

**Run the tests:** `make test` (or, in `backend/`: `pip install -r requirements-dev.txt`, then `python -m pytest`).
To run them on PostgreSQL: `DATABASE_URL=postgresql+psycopg://user:pass@host/db python -m pytest`.
Before a pull request: `make check`.

**Changing the database schema:** edit `app/infrastructure/models.py`, then (in `backend/`)
`alembic revision --autogenerate -m "what changed"`, check the new file in `migrations/versions/`, and commit it.
It's applied automatically at the next start.

---

## Deploying on a server

One Linux server (a small VPS is enough to start) with Docker:

```bash
git clone git@github.com:AchrefHemissi/ChouflyAd.git && cd ChouflyAd
cp .env.example .env
#   in .env set: MOCK_MODE=0, the API keys, SESSION_HTTPS_ONLY=1,
#   SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))">
#   POSTGRES_PASSWORD=<another long random value>
make up                                                      # docker compose up -d --build --remove-orphans
make cli-docker ARGS="create-user --email you@example.com"
```

This starts three containers: **db** (PostgreSQL), **backend** (the API, with FFmpeg and Arabic fonts inside) and
**frontend** (nginx: the pages, and the way in to the backend, which is not reachable from outside). Data lives in
Docker volumes: `pgdata` (database) and `media` (files). The frontend listens on `127.0.0.1:8000` only, so put
**HTTPS** in front, e.g. with Caddy 2.5 or later (`/etc/caddy/Caddyfile`, it gets the certificate automatically):

```
chouflyad.com {
    reverse_proxy 127.0.0.1:8000
}
```

Then go through the [deployment checklist](docs/deployment-checklist.md): SSH keys only, firewall, Caddy timeouts,
fail2ban, updates.

The containers have fixed addresses on their own network (`10.231.42.0/24`, in `docker-compose.yml`): that is how
nginx and the backend know which server to believe about the visitor's address, for the rate limits. The first
`make deploy` after this change needs `docker compose down` before it, so Docker makes the network again.

| Task | With `make` | The same without `make` |
|---|---|---|
| Health check | | `GET /healthz` returns `{"ok": true}` when the app and database are fine (Docker uses it too) |
| Logs | `make logs S=backend` (`S=frontend` for nginx) | `docker compose logs -f backend` |
| Update (migrations run by themselves) | `make deploy` | `git pull && docker compose up -d --build --remove-orphans` |
| Backup (daily), plus a copy of the `media` volume | `make backup` | `docker compose exec db pg_dump -U chouflyad chouflyad > backup.sql` |
| Admin commands | `make cli-docker ARGS="list-users"` | `docker compose exec backend python -m app.cli list-users` |

No `make` on the server yet? `sudo apt install make` (Debian, Ubuntu).

- The first update after the split into backend + frontend needs `--remove-orphans` (included in `make up` and
  `make deploy`), to stop the old `app` container that held port 8000.
- **Moving your local ads to the server:** copy your `backend/projects/` folder into the `media` volume, then run
  `make cli-docker ARGS="import-legacy --email you@example.com"`.

### Scaling later

Today it's one app process: background jobs and login throttling live in memory. That's fine for a first group of
users. The jobs are async: one process waits for many AI calls at once, up to each provider's limit (`JOB_LIMITS` in
`.env`, see [decision 005](docs/decisions/005-async-jobs-before-redis.md)). When you need more: move jobs to a queue
(e.g. RQ + Redis) so several app processes can run, and media to object storage (S3 / Cloudflare R2). The database
part is already ready for that (PostgreSQL, row locking on updates). The order: [roadmap](docs/roadmap.md).

### Not built yet

Payments, email verification at sign-up, usage limits per account, and a library of consenting Tunisian voice
actors. See the [roadmap](docs/roadmap.md).

---

## License

Copyright © 2026 Mohamed Achref Hemissi.

chouflyAd is free software under the [GNU Affero General Public License v3.0](LICENSE). You can use, study,
change and share it. If you run a modified version as a service for other people, you must publish your changes
under the same license.
Third-party libraries keep their own licenses. Note that Remotion (the live preview) has its own license: free for
companies of up to 3 people, paid from 4 (see [decision 010](docs/decisions/010-remotion-for-the-preview.md)).
Contributors are listed in [CONTRIBUTORS.md](CONTRIBUTORS.md).
