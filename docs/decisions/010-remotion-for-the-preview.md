# 010: Remotion for the live preview; ffmpeg keeps making the final video

- **Date:** 2026-12-12
- **Status:** Proposed
- **Ticket:** #20 (part of #44, the AI video editor)

## The problem
The editor in [the vision](../vision/ai-video-editor.md) promises that text, subtitles, music and the end card
"play live, before anything is paid for". Today the studio shows one scene at a time (`Stage` in `Studio.tsx`) and
plays the ad by chaining `<audio>` and `<video>` elements (`playAt`). There are no labels at the right moment, no
subtitles, no end card, and gaps between scenes. To see the real ad, the seller has to put it together on the
server (`assemble.py`, ffmpeg), which takes a while and has to be redone after every change.

The question (#20): should we use [Remotion](https://www.remotion.dev) for the preview, for the final video, or
not at all?

## What we tried
A live preview built with Remotion's Player, tried on the local Hares ad (9 scenes). It is what the Video step
shows now (`frontend/src/app/ad/preview/`):
- `fromAd.ts` turns today's ad into what the preview plays, **with the same rules as `assemble.py`**: each scene
  lasts its voice plus the 0.12 s breath, the price label appears on its word (`cue_time`), subtitles are cut and
  timed the same way (`caption_chunks`), a clip shorter than its scene holds its last frame, and the end card
  fades in over the last scene. Tests compare it with the backend's output on the same lines.
- `AdVideo.tsx` draws the ad on the same 1080 × 1920 canvas as the backend's labels and subtitles, with the same
  sizes, colours and places.
- A scene with no video yet shows its picture while its voice plays, so the preview works before anything is
  paid for.

What it showed:

| | Result |
|---|---|
| **Plays the whole ad** | yes: one timeline, no gaps, seeking anywhere, labels and subtitles on time, the end card |
| **Matches the final video** | yes, after the fixes below: same font, sizes, places, end card, sounds and voice balance |
| **Size** | about 116 kB gzipped (Remotion and its Player), loaded only when the preview opens. The app itself doesn't grow |
| **Speed** | plays smoothly on a laptop. Phones: to try in #50 |
| **License** | free for a company of **up to 3 people**, commercial use included, with all features. From 4 people on, a paid Company License is needed (from $100 a month for automation; Enterprise from $500). See [their FAQ](https://www.remotion.dev/docs/license/faq) |

**How the preview matches the final video** (the first try had five differences; all are fixed):
1. **One font file:** `backend/assets/fonts/DejaVuSans-Bold.ttf` (Latin and Arabic). The server draws with it
   first (`config.AD_FONT`), the preview loads the same file (`GET /api/preview/font`). Text sizes shrink to fit
   the same way (`_fit`), and boxes are sized to the real letters, so labels, subtitles and the end card land on
   the same pixels (checked side by side, Latin and Arabic).
2. **Text kept off the face:** the server measures where the face is once per clip (or picture) and saves it in
   the scene (`face`); the final video uses that saved band, and the preview runs the same rule (`places()`,
   ported with tests comparing both).
3. **The end card:** the brand kit's logo on its light card (else the brand's name), over the last frame held and
   blurred, fading in after the last scene, as `join_command` does.
4. **The sounds under the voice:** the place sound (made once per kind of place, shared by every ad) and the
   music when it is on, at the server's volumes, fading in and out the same way. The trial watermark too.
5. **Voice loudness:** the server measures each voice's gain once (`gain`, the same -16 LUFS rule as the final
   video). A browser can't play louder than the file, so the preview lowers everything by the biggest boost:
   the balance between voices, music and place sound is the same.

These measures are made by `POST /api/projects/<id>/preview` when the preview opens (free; only what changed is
measured again). Opening it the first time for a new kind of place makes that place sound (ElevenLabs, our cost,
once for every ad), as putting the video together already did.

## What we decided
- **Remotion for the preview only.** It is what makes the editor feel live: every change (text, timing, order,
  end card) shows at once, for free.
- **The live preview is always what the seller sees.** The MP4 is built only when they export or download it. If
  nothing changed since the last build, the file they already have is downloaded at once. Building costs no
  credits (only our server's time), so Export shows no price, just "preparing your video…".
- **ffmpeg keeps making the final video** (`assemble.py`). It already works, runs on our server with no license
  question per render, and needs no Node or Chrome in production.
- **Both read the same data:** the ad as a timeline (decision [009](009-the-ad-as-a-timeline.md)), with the same
  rules in both. When a rule changes, it changes in both, with tests comparing them.
- **Editing by talking to Claude** fits this well: the assistant changes the ad's data (#54, #55), and the
  preview plays the change at once, before Apply and before anything is paid for.

## What we did not choose, and why
- **Remotion for the final video too** (rendering on the server or on Lambda): one renderer would mean no
  differences at all. But it needs Node and Chrome on the server (or AWS Lambda), slower renders than ffmpeg on
  our small server, and every render counts toward the paid license once we are more than 3. We can look at it
  again if keeping both renderers in step costs too much.
- **Our own preview without Remotion** (`<video>` and `<audio>` elements and CSS): no license, but we would write
  the frame timing, seeking, freezing and syncing ourselves. Remotion already does this well.
- **No live preview:** the seller would put the ad together on the server after every change. It's slow, and it
  breaks the editor's promise.

## What it means
- **The license:** we are free while the company is 3 people or fewer. The day we hire a fourth, we buy a
  Company License. This goes on the list of costs.
- **#50** puts the preview in the middle of the editor, with **Export** in the top bar (build, then download), and
  tries it on phones.
- **#48 / #49:** once the ad is stored as a timeline, `fromAd.ts` reads decision 009's shape instead of today's.
- **The Video step already works this way:** it always shows the live preview, and Download builds the MP4 only
  when the last one no longer matches the ad (`final.fresh`, from a fingerprint of what the video is made from,
  `projects.final_inputs`). The editor (#50) moves this into its top bar.
