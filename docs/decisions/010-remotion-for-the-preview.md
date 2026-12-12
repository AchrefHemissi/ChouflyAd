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
| **Matches the final video** | the label and subtitle look and places match frame for frame (scene 8 with "3 = 99 DT"). Differences listed below |
| **Size** | about 116 kB gzipped (Remotion and its Player), loaded only when the preview opens. The app itself doesn't grow |
| **Speed** | plays smoothly on a laptop. Phones: to try in #50 |
| **License** | free for a company of **up to 3 people**, commercial use included, with all features. From 4 people on, a paid Company License is needed (from $100 a month for automation; Enterprise from $500). See [their FAQ](https://www.remotion.dev/docs/license/faq) |

**Differences from the final video,** all fixable:
1. **The font:** the server uses DejaVu Sans Bold, the browser uses Arial. Fix: one font file for both (a web font
   in the app, the same file as the server's `FONT_PATH`).
2. **Moving away from the face:** the server moves the label and the subtitles when a face is in the way
   (`places()`). The preview uses the default places. Fix: the server saves the face band once per picture or
   clip, and both read it.
3. **Not yet in the preview:** the logo on the end card, the music, the place sound and the trial watermark.
4. **Loudness:** the server evens out the voices. The preview plays them as recorded.

## What we decided
- **Remotion for the preview only.** It is what makes the editor feel live: every change (text, timing, order,
  end card) shows at once, for free.
- **The live preview is always what the seller sees.** The MP4 is built only when they export or download it. If
  nothing changed since the last build, the file they already have is downloaded at once. Building costs no
  credits (only our server's time), so Export shows no price, just "preparing your video…".
- **Before the preview replaces the built video on screen,** the differences below are fixed, so what the seller
  watches is what they download.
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
- **To do in the backend:** one shared font file, and the face band saved with each picture and clip.
- **The Video step already works this way:** it always shows the live preview, and Download builds the MP4 only
  when the last one no longer matches the ad (`final.fresh`, from a fingerprint of what the video is made from,
  `projects.final_inputs`). The editor (#50) moves this into its top bar.
