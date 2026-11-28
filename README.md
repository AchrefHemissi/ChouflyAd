# chouflyAd (internal version)

Video ads in Tunisian Derja for e-commerce sellers. *Chouf* = look.

Makes a 9:16 video ad in Tunisian Derja from product photos:

1. **Products**: upload photos and the seller's text (Arabizi / Derja / French is fine)
2. **Script**: write the Derja lines yourself (**✍ Write my own script**), or let Claude write the script + shot list, and correct it
3. **Voice**: you record each line in the browser, and ElevenLabs turns it into a pro voice **keeping your Tunisian accent**
4. **Actor**: one AI person used in every scene
5. **Scenes**: image of each scene (actor + the real product), then a lip-synced talking clip or a b-roll clip
6. **Final video**: everything joined with voice, on-screen text and optional music, then download the MP4

The app works one step at a time (Retour / Continuer), in **French or Arabic** (switch FR / ع in the top corner).
Each step can be redone on its own, and the app logs the cost of every ad.

---

## 1. Install (once)

**Windows**
1. Install **Python 3.11+** from python.org (tick *"Add Python to PATH"*).
2. Install **FFmpeg**: open PowerShell and run `winget install Gyan.FFmpeg`, then close and reopen PowerShell.
3. In the `ad-studio` folder, open PowerShell and run:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```

**Mac**
```
brew install python ffmpeg
cd ad-studio
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## 2. Run

```
python run.py
```
The app opens at **http://127.0.0.1:8000**. Stop it with `Ctrl+C`.
(Next time: activate the venv again (`.venv\Scripts\activate` or `source .venv/bin/activate`), then `python run.py`.)

## 3. Try it free first (test mode)

`.env` starts with `MOCK_MODE=1`. No API is called and it costs nothing: you get a sample Hares script, placeholder images
and clips, and your own voice. Use it to learn the flow and check that recording, FFmpeg and the final video all work.

## 4. Real mode

Get the keys and put them in `.env`:

| Key | Where | Used for |
|---|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com | Derja script (**optional**: not needed if you write your own script) |
| `ELEVENLABS_API_KEY` | elevenlabs.io → Profile → API keys (**Starter plan or higher**: the free plan is not licensed for ads) | Voice |
| `ELEVENLABS_VOICE_ID` | optional, you can pick the voice in the app | Default voice |
| `FAL_KEY` | fal.ai → Dashboard → Keys (add credit) | Images, lip sync, b-roll |

Then set `MOCK_MODE=0` and restart `python run.py`. The top bar shows green pills when the keys are found.

**Tip:** start with a cheap test. Make 1 talking scene and 1 b-roll scene, check the quality, then do the whole ad.

## 5. Models and cost

Default models (change them in `.env` if fal.ai renames them or you find a better/cheaper one):

| Step | Model | Approx. price |
|---|---|---|
| Actor image | `fal-ai/nano-banana` | ~$0.04 / image |
| Scene image (actor + product) | `fal-ai/nano-banana/edit` | ~$0.04 / image |
| Talking clip (lip sync) | `fal-ai/bytedance/omnihuman` | ~$0.14 / second |
| B-roll clip | `fal-ai/kling-video/v2.5-turbo/pro/image-to-video` | ~$0.07 / second (5 s or 10 s) |
| Voice | ElevenLabs speech-to-speech | part of your plan's credits |

A ~30 s ad with 4 talking scenes is roughly **$3–6** if each shot works first time. Every "Redo" costs again.
The cost box at the bottom of each ad is an **estimate** from the rates in `.env`; compare it with your real
fal.ai and ElevenLabs bills and fix the rates so your numbers are right.

## 6. Writing your own script

Click **✍ Write my own script**. You get 3 starter lines (hook → product → price + call to action) and matching scenes.
- Type each voice line in Derja, the way you will say it. Keep French words in Latin letters ("اعمل commande توّا").
- **+ line** adds a line with its own talking scene. Change a scene to **broll** to show the product while your voice plays.
- Image prompts are in English and describe each scene ("The same man wearing the baggy pants, Sidi Bou Said, sunset").
  Leave the defaults if you are not sure.
- Click **Save script**. The Voice step appears below it.

## 7. Tips for good results

- **Voice:** quiet room (a closet full of clothes is perfect), phone/mic ~20 cm away, read like a real ad with energy.
  Keep each line short (4–6 s): lip sync looks better and costs less.
- **Product photos:** clear, front view, plain background. The image model copies them, so check every scene image
  against the real product (cut, seams, piping) before making its clip.
- **Actor:** regenerate until you like the face *before* making scenes. Changing the actor later means redoing the scenes.
- **On-screen text** works best in Latin letters / numbers ("131 DT → 99 DT", "Commandi tawa").
  For full Derja captions, add them in CapCut after downloading.
- **Music:** only use music you have the right to use in ads.
- **Before posting:** have a Tunisian listen, and tick the *AI-generated* label on Meta/TikTok.

## 8. Where things are saved

Each ad is a folder in `projects/` (photos, recordings, voices, images, clips, final videos, `project.json`).
To delete an ad, hover over its card on the home page and click the ✕. This removes its whole folder
(photos, recordings, images, clips, videos) and can't be undone. You can also remove single product photos with the ✕ on each photo.

## 9. Problems

| Problem | Fix |
|---|---|
| `ffmpeg` pill is red | FFmpeg not installed or not in PATH. Reinstall and reopen the terminal. |
| Microphone does not work | Use the app at `http://127.0.0.1:8000` (browsers only allow the mic on localhost/https) and allow the mic. Or upload an audio file instead. |
| "FAL_KEY is missing" / red pills | Check `.env` spelling, no spaces around `=`, then restart. |
| A fal.ai model error like "not found" or "unexpected field" | The model ID or its settings changed. Check the model page on fal.ai and update `FAL_*_MODEL` / `FAL_*_EXTRA` in `.env`. |
| Lip sync error about length | A line is over 30 s. Split it into two lines. |
| Arabic letters look wrong on the video | Set `FONT_PATH` in `.env` to a font with Arabic (e.g. `C:/Windows/Fonts/arialbd.ttf`). |

## 10. Rules

- Only clone or convert voices you have **written permission** to use.
- Don't use real people's faces without permission. The AI actor is generated.
- Label AI ads as AI-generated where platforms require it.

## 11. Next steps toward the public website

This version is for internal use only (no login, runs on your laptop). To open it to clients later you'll need:
user accounts, credit packs with Konnect/Flouci payment, a job queue and cloud storage, a server, a voice library
of consenting Tunisian voice actors, ad templates per niche, and moderation. The pipeline code (`app/generators.py`,
`app/assemble.py`, `app/script_writer.py`) can be reused as-is.
