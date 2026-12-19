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
  <a href="https://github.com/AchrefHemissi/ChouflyAd/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/AchrefHemissi/ChouflyAd/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-2D3034?style=flat-square&labelColor=1A1C1E">
</p>

<p align="center">
  <b>An open-source workflow that turns product photos and a voice in Tunisian Derja into a 9:16 video ad.</b>
</p>

<p align="center">
  <a href="#why-this-exists">Why</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#example-a-real-ad-prompt-by-prompt">Example</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#documentation">Docs</a>
</p>

---

<p align="center">
  <img src="docs/assets/example/hares-baggy-ad.gif" width="260" alt="A real ad made by chouflyAd: Hares Baggy, 19 seconds">
</p>

<p align="center"><i>A real ad made by the system: 2 photos and 4 lines of the seller's voice in, 19 s of 1080×1920 video out.<br>
No prompt written by hand. <b>$4.40</b> in provider costs.</i></p>

| 🗣️ **Derja lip-sync** | 🎬 **A crew of AI roles** | 💬 **A chat that builds the ad** | 🧱 **Edit in plain words** | 💸 **Never pays twice** |
|:-:|:-:|:-:|:-:|:-:|
| The seller's own voice is kept, the lips are redrawn on it | Director, Cameraman, Checker, Inspector, like a real shoot | Copilot fills the forms and writes the scenes | A timeline of layers, no prompting | Credits held first, refunded on failure |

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

Accounts, a credits meter that refunds failed steps, French / English / Arabic and a cost log of every provider
call are built in.

### The workflow in one picture

| Scene kind | Made by | About |
|---|---|---|
| Pictures (actor, place, scene) | Nano Banana 3 | $0.08 each |
| Talking clip | OmniHuman (acting), then Sync 3 (lips on your voice) | $0.24-0.29 / s |
| Product shot | Kling 2.5 Turbo | $0.07 / s |
| Voice | ElevenLabs speech-to-speech | $0.12 / min |
| Planning, directing, checking | Claude through OpenRouter | cents per ad |

## Example: a real ad, prompt by prompt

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

![Frames of the ad: talking scenes and product shots](docs/assets/example/contact-sheet.jpg)

Every prompt, each step's cost, and **what was not good** (flat light, stiff talking scenes, a clip paid for longer
than used) are in **[the full walkthrough](docs/example-baggy-ad.md)**.

## Highlights

### 💬 Copilot: one sentence in Derja is enough

The seller adds photos and writes in their own words. Copilot answers in the same language, fills only what is
missing, writes the scenes, and **offers** each paid step as a button with its price. Nothing costs money until the
seller taps, and every change has an **Undo**. Code keeps the order of the steps and checks every change the AI makes.

| | |
|:-:|:-:|
| ![One sentence in Derja, Copilot fills the card and asks the next question](docs/assets/copilot/2-first-message.png) | ![Seven scenes written and placed on the timeline, with Undo](docs/assets/copilot/3-scenes-made.png) |
| **Understands Derja.** Fills "what is this ad for" and asks the next thing, with tap-able answers. | **Writes the scenes.** They land on the timeline at once, with one step of Undo. |

How it was built: **[Copilot](docs/copilot.md)**.

### 🧱 The ad is a timeline of layers

Text, video, scenario, actor, place, voice. The seller edits any layer in plain words and the AI writes the model
prompts later. A changed scene is marked out of date, with the price to redo it.

| | |
|:-:|:-:|
| ![The timeline editor](docs/assets/screens/timeline-editor.png) | ![A scene's scenario card](docs/assets/screens/scenario-card.png) |
| **The editor.** Live preview, chat and layers side by side. | **A layer's card.** Plain words in, prompts out. |

### 🎬 A crew, not one big prompt

One AI role decides each part: the Director plans the shots and casts one character, the Cameraman writes the
picture and video prompts, the Checker and the Inspector catch mistakes **before** the video is paid. The result of a
real run, an actor picked from three candidates:

![Three actor candidates and the chosen one](docs/assets/example/actors.jpg)

[The agents](docs/agents.md) · [The same run, prompt by prompt](docs/example-baggy-ad.md)

### 💸 Cost by design

The script is cut into scene kinds and each kind goes to the cheapest model that works. Failed steps are refunded
and saved answers are reused. The benchmark compares every model combination we tried: **[benchmark](docs/benchmark.md)**.

More screens: [landing page](docs/assets/screens/landing.png) · [video settings](docs/assets/screens/video-settings.png).
The Copilot shots are from a real run (no paid step tapped); the editor shots are from free test mode, so the
preview stays black.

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
[docs/](docs/README.md). The full tour of the code: [development](docs/development.md).

## Quick start

On Linux or Mac, with **Python 3.11+**, **Node.js 20+** and **FFmpeg**:

```bash
make install    # Python and npm packages, .env from .env.example
make dev        # backend (8000) + frontend (5173) in one terminal
```

Open **http://localhost:5173** and create an account. It starts in **test mode** (`MOCK_MODE=1`): no API is called and
it costs nothing, with placeholder pictures and clips, so you can learn the flow for free.

**Real mode** needs three keys in `.env` (`OPENROUTER_API_KEY`, `ELEVENLABS_API_KEY`, `FAL_KEY`) and `MOCK_MODE=0`. An
ad costs about $4-5 in provider costs. Windows steps, the keys, the models and their prices:
**[setup guide](docs/setup.md)**.


## Documentation

| | |
|---|---|
| [Benchmark](docs/benchmark.md) | the model combinations we tried, the cost split, the problems and the fixes |
| [Copilot](docs/copilot.md) | How the chat that builds the ad works, with screenshots |
| [The agents](docs/agents.md) | Copilot, Product look, Director, Cameraman, Checker, Inspector |
| [Example run](docs/example-baggy-ad.md) | a real ad, every prompt and cost |
| [Setup](docs/setup.md) | install, run, test mode, real mode and models |
| [Using the app](docs/using-the-app.md) | writing a script, tips for good results |
| [Costs and credits](docs/costs-and-credits.md) | what each call costs, the credits meter, never paying twice |
| [Contributing](CONTRIBUTING.md) · [Development](docs/development.md) | how to help, the rules, and a tour of the code |
| [Deployment](docs/deployment.md) | putting it on a server, scaling, what is not built |
| [Data and privacy](docs/data-and-privacy.md) · [Errors and troubleshooting](docs/errors-and-troubleshooting.md) | |
| [Decisions, concepts, roadmap, security, vision](docs/README.md) | why it is built this way |


## License

Copyright © 2026 Mohamed Achref Hemissi.

chouflyAd is free software under the [GNU Affero General Public License v3.0](LICENSE). You can use, study,
change and share it. If you run a modified version as a service for other people, you must publish your changes
under the same license.
Third-party libraries keep their own licenses. Note that Remotion (the live preview) has its own license: free for
companies of up to 3 people, paid from 4 (see [decision 010](docs/decisions/010-remotion-for-the-preview.md)).
Contributors are listed in [CONTRIBUTORS.md](CONTRIBUTORS.md).
