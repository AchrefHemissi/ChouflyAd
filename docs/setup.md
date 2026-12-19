# Setup: install, run and real mode

How to run chouflyAd on your computer, in free test mode or with real AI providers.

[← Back to the README](../README.md)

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
Every `python …` command in these docs runs from the `backend` folder. `.env` stays in the repository folder, next
to the main README. `python run.py` opens http://localhost:5173 for you. Stop each server with `Ctrl+C`.

`npm test` runs the frontend tests, `npm run build` checks the types and builds the production files into
`frontend/dist/`, `npm run preview` serves those built files the way production will.
</details>

<details>
<summary><b>Updating from an older version</b></summary>

Run `make install` (or `pip install -r requirements.txt`) again for new packages, start the app once, then put the
ads you already made under your account (see [Bring the ads you made before](data-and-privacy.md#bring-the-ads-you-made-before-under-your-account)).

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
