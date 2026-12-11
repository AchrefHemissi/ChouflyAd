# The video pipeline: where we are, and where we go

- **Date:** 2026-12-11
- **Status:** Proposal, for discussion. Nothing here is built yet.
- **Read with:** [model-watch](https://github.com/AchrefHemissi/ChouflyAd/blob/docs/model-watch/docs/model-watch.md)
  (new models and prices, on the `docs/model-watch` branch), issues #20 (pro editor, Remotion) and #30 (editor
  without steps).

## Who it's for

Our **first clients are e-commerce sellers in Tunisia**. The **final goal is the big brands**. They don't want the
same thing, so the plan serves the sellers now and builds toward the brands.

| | E-commerce sellers (now) | Big brands (the goal) |
|---|---|---|
| Budget | a few dinars per ad: price matters most | pays for quality, but expects it every time |
| Look | real, "filmed on a phone" (UGC) works, even sells better | cinematic: lighting, camera moves, colour, 1080p or more |
| Speaking | their own voice and Derja, roughly in sync is acceptable | **exact lip-sync and pronunciation**, the brand's voice |
| Way of working | one person, a few clicks, an ad in minutes | a scenario and a storyboard, approved before filming, several rounds of changes |
| Products | photos taken on a phone | packshots, a brand kit (logo, colours, fonts), several formats (9:16, 1:1, 16:9) |

## How an ad is made today

```
1. Plan      Claude splits the seller's Derja text into blocks: "talking" (said to the camera) or "broll" (a product
             shot with the voice over it). For each block it writes, in English: meaning, tone, one action, the
             first pose, the framing and the camera move.                                  services/scenario.py
2. Voice     The seller records each line. ElevenLabs speech-to-speech turns it into a chosen voice and keeps the
             Tunisian accent.                                                  generators.convert_voice
3. Actor     Nano Banana Pro makes the actor's portrait (3 to choose from), or cleans up a real person's photo.
4. Pictures  One still per scene: actor + up to 3 product photos + the place → Nano Banana Pro edit, at 1K.
5. Clips     Talking: the still + the voice + an English acting direction → OmniHuman animates it
             (v1.5 in HD, v2 in Standard). Product shot: the still + a camera move → Kling 2.5 Turbo, 5 or 10 s.
                                                                               generators.make_scene_clip
6. Final     ffmpeg joins the clips at 720 × 1280 with clean cuts and the place's sound. Music and subtitles are
             off by default.                                                               services/assemble.py
```

**The key fact:** every talking clip is **one still photo that a model animates to match the sound**. Most of the
problems below come from that.

## What's wrong

### 1. The characters don't match what they say

| Cause | Detail |
|---|---|
| The face is animated after the fact | OmniHuman only gets the sound and one English sentence. The lips follow the audio, but the acting is a guess. The still was also made **without knowing the action**: a pose with the hands down can't easily become "points at the price". |
| HD uses the weaker lip-sync model | In a public test, lips closed right on b/m/p sounds 14/17 times with OmniHuman 1.5 (HD) and 16/17 with v2 (Standard). **HD pays more for worse lip-sync.** |
| Derja was never tested | No model says it supports Arabic dialects; nobody has measured them on Derja sounds. |
| Long clips from one still | A talking block can last 12 s from a single picture: the face drifts and the movement repeats. |
| The voice may not fit the face | The ElevenLabs voice is chosen apart from the actor: nothing checks that a young man's face gets a young man's voice. |

### 2. The videos don't look like real ads

| Cause | Detail |
|---|---|
| The prompts ask for amateur on purpose | "shot on iPhone", "candid phone photo", "no retouching" in every picture (`services/prompts.py`). Right for sellers' UGC, wrong for brands. |
| Low-resolution pictures | Stills are made at **1K** (about 576 × 1024), then animated and enlarged: detail is lost at the start. |
| HD is delivered in 720p | The final video is 720 × 1280 unless `VIDEO_SIZE=1080` is set. **HD clips are paid in 1080p and shrunk to 720p.** |
| Nothing makes it "a film" | No music, no subtitles, no colour grade (each clip keeps its own colours), one actor, one place, one framing for a whole block, talking heads facing the camera. |

### 3. The price is high

| | Talking (4 scenes, 20 s) | Product shots (2 × 5 s) | Pictures (6) | **Total** |
|---|---|---|---|---|
| Standard (free trial) | $2.10 | $0.42 | $0.90 | **$3.42** |
| HD | $3.20 | $0.70 | $0.90 | **$4.80** |

- **Talking clips are 61–67 % of the cost**, pictures about 26 %.
- **Money spent for nothing:** 1080p paid and delivered in 720p; pauses inside recordings paid twice (ElevenLabs and
  the talking clip) and kept as dead air; short lines padded with silence to 4 s for OmniHuman v2 (cut from the final
  video, but paid); every redo is paid in full.

**What it means for us.** A credit costs us about $0.02 (`services/credits.py`: credits are priced on our provider
cost) and sells for, before VAT (19 % assumed, prices are VAT included):

| Pack | Price | Credits | One credit, before VAT | Gross margin on provider cost |
|---|---|---|---|---|
| Starter | 59 TND | 480 | ≈ $0.034 | ≈ 39 % |
| Agence | 299 TND | 3,200 | ≈ $0.026 | ≈ 20 % |

Before the ElevenLabs plan, the server and payment fees. Every dollar saved on providers is margin, or a lower price
for sellers: **cost is the first thing to fix for our first clients.**

## The plan

### Phase 1: cheaper and better for sellers, same pipeline

No new pipeline, no product decision: settings and small code changes. **Built:** pull requests #36 (merged) and #38.

| Change | Effect | Status |
|---|---|---|
| **No more dead air:** joins between lines from ≈ 0.5 s to ≈ 0.24 s, the hook starts at once, the end card from 1.6 s to 1 s, long pauses inside recordings shortened to 0.25 s **before** ElevenLabs (they were paid twice). Measured on two real ads: a 55 s ad had 17 silent gaps, an 11 s ad about 5 s of silence. | tighter, more professional ads; fewer paid seconds | ✅ #36, merged |
| **HD delivered in 1080p** (the size follows the ad's quality; Standard stays 720p) | HD finally looks HD | ✅ #38 |
| **Pictures on Nano Banana 3 at 2K** (≈ $0.06 instead of $0.15 at 1K). Billed by tokens: the cost fal reports in its answer is recorded. | sharper **and** about 60 % cheaper | ✅ #38: test 3 real scenes before merging (≈ $1) |
| **OmniHuman 2.0 through BytePlus** when its keys are set, fal as backup | the same model, cheaper | ✅ #38: BytePlus lists $0.07/s for the **30–300 s tier**; our clips are 4–12 s, so check the short-clip price first |
| **Voice and actor:** on the Actor step, actors that fit the voice's gender come first, and a note shows when they don't. (The voice is chosen **before** the actor, so the actor follows the voice.) | fewer "wrong voice" ads | ✅ #38 |
| **Place sound on ElevenLabs SFX v3** (v2 is removed on **2027-03-01**), made into a seamless loop by the app | keeps working | ✅ #38: listen to one before merging |
| HD talking clips on OmniHuman 2.0 (better lip-sync) | better lip-sync, cheaper HD | ⏸ not switched: fal doesn't state its resolution (most likely 720p); test it side by side first (`compare-lipsync`) |

**Expected:** a Standard ad from about **$3.42 to about $2.20 (−36 %)**, with sharper pictures and the same talking model.
That figure holds if Nano Banana 3 really costs ≈ $0.06 at 2K and BytePlus's short-clip price is close to $0.07/s.

### Phase 2: a test run to choose the target pipeline

One real Derja script, 3 shots, the same actor and product, through:

1. **Today's pipeline**, with the Phase 1 settings: the reference.
2. **Performance, then a lip-sync pass:** a video model makes the moving shot (acting, camera), then a video-to-video
   lip-sync model forces the mouth onto the exact Derja audio (Sync Labs, LatentSync…).
3. **A model guided by the voice:** the actor picture + the seller's line as an audio reference (MAGI-2 and HappyWan
   on fal; FLUX 3.1 if it accepts audio).

What we judge, on each shot:

- lips on Derja sounds (b/m/p closing, timing)
- whether the acting fits the words
- the same face across shots
- how cinematic it looks
- cost per second
- waiting time

The `compare-lipsync` command already builds side-by-side videos with prices: extend it rather than starting over.

- **Budget:** about $10–15.
- **Deadlines:** HappyWan is half price until about **14 December**, FLUX 3.1 until **23 December**.

### Phase 3: brand mode, on the pipeline that wins

The idea: **one model no longer does both jobs**, making the shot look good and moving the lips.

```
1. Storyboard   scenario → shot list: short shots (3–6 s), several per talking block, varied angles.
                The client approves STILLS before any video is paid.
2. Stills       2K, with a "cinematic" style sheet (lens, lighting, colour) instead of "phone photo".
3. Performance  a video model makes the moving shot, acting that fits the words, real camera moves.
4. Lip-sync     a pass that puts the mouth on the EXACT audio: exact pronunciation whatever step 3 did.
5. Finish       1080p (4K later), one colour grade for the whole ad, music, sound, subtitles, the brand's end card.
```

What brands need on top of the pipeline:

- storyboard approval and rounds of changes, without paying the whole ad again
- a brand kit: logo, colours, fonts
- several formats from one storyboard: 9:16, 1:1, 16:9
- the voice: their spokesperson's own voice (as today), or consenting voice actors
- the rights: written consent for every real face and voice used

**Sellers get the same pipeline with a lighter preset:**

- fewer, longer shots
- the UGC style instead of the cinematic one
- no storyboard step
- no lip-sync pass, where the test shows it isn't needed

So we build **one** pipeline, not two.

## Questions to discuss

1. **Keep two tiers (Standard, HD) for sellers, or one good default?** If HD only means "1080p and a costlier
   model", Phase 1 may make one tier enough.
2. **Lower prices, or more margin?** When the cost drops by a third, do pack prices drop, or do we keep the margin
   to pay for the brand work?
3. **Storyboard first for everyone?** Approving stills before the video saves money on redos for sellers too, but adds
   a step to a flow that should take minutes.
4. **The voice for brands:** their own spokesperson, voice actors, or a text-to-speech voice once one speaks good Derja?
5. **The editor (#20, #30):** brand mode wants shots on a timeline; that's the moment to decide the steps vs the
   editor, and the ad's data format.
6. **Which providers to trust with brands' data:** fal, BytePlus, ElevenLabs, OpenRouter. Brands will ask.
7. **Choosing models automatically (#37):** a catalog of models and providers, scored on our own Derja tests, so the
   app picks the cheapest one that is good enough for each tier. When is it worth building?

## Sources

- **Code:**
  - `backend/app/services/scenario.py`, `prompts.py`, `generators.py`, `assemble.py`, `credits.py`
  - `backend/app/infrastructure/config.py` (models, sizes, prices)
- **Prices and new models:** the `docs/model-watch` branch. The prices there are list prices on the dates shown: check
  each one again before switching.
- **The lip-sync test** (b/m/p closing): <https://budgetpixel.com/learn/best-ai-lip-sync> (2026-12-08).
