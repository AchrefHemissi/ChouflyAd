# Benchmark: how the workflow got here

chouflyAd makes a 9:16 video ad for a Tunisian seller from product photos and the seller's own voice in Derja.
This page tells how the pipeline changed, what each model combination gave, the problems we met and how each one was
fixed. Everything below comes from the commits and the code (issue numbers in brackets); lines marked
**⟨to fill in⟩** are results that were judged by eye and not written down yet. The mouth meter is home-made and only a hint.

> Prices are provider list prices on the dates of the work (Nov–Dec 2026). Models change fast: this page is a
> snapshot, and `docs/model-watch.md` is the running log of what came out since.

## 1. The talking scene: the combinations we tried

The talking scene (the actor speaks to the camera, in Derja, with the seller's real voice) is the hard part. No big
model documents Tunisian Derja, so each combination was judged on a real Derja line.

| # | Combination | Acting | Lips on Derja | Verdict |
|---|---|---|---|---|
| 1 | OmniHuman v1.5 / v2 alone (picture + voice → clip) | natural: small gestures, eyes on the camera, product unchanged | close, not exact: mouth meter 0.57 (first test, 16 Dec, #78) | Default since 28 Nov (v2). Kept as the base. |
| 2 | HeyGen Avatar 6 | strange: points at the trousers, shows the leg, looks down for ~1.5 s, an extra line of piping appeared | better: mouth meter 0.76, and the best lips of the three for the user | Tried 16 Dec (#78), **not kept**: "better lips, but weird acting". Still selectable with `FAL_LIPSYNC_MODEL`. |
| 3 | Seedance 2.0, Veo 3.1, Kling LipSync | **Seedance:** the best acting and place of all tests (calm, small natural gestures, real courtyard). **Veo:** natural, solid stance, one open hand, same pants as the picture. **Kling LipSync (on top of OmniHuman):** mouth movements still big, sometimes distorted. | **Seedance** speaks its own invented Arabic, not the seller's recording (the docs say the audio is only a reference), so "the voice is totally wrong". **Veo** said the exact Derja words when they were written in the prompt, but the seller's real voice is lost. **Kling LipSync** left the lips close to OmniHuman's. | Tried 16–17 Dec on a Derja line and not kept (#95). Seedance: can't speak Tunisian, kept for a later ticket (#92). Veo: messy teeth and a head that drops after the line; the user judged the result "not good enough" and the seller's own voice is a must. Kling LipSync: no better than OmniHuman, $0.014/s. |
| 4 | Wan 2.7 | natural, like a real creator: points, hand on the hip, leans in, product unchanged | not measurable by the meter (he tilts his head); not judged by a Derja speaker | Tried once (16 Dec, #78) and set aside when OmniHuman + Sync 3 won. `compare-lipsync` films the same scene with several models side by side with their prices. |
| 5 | **OmniHuman for the acting, then Sync 3 redraws only the mouth on the seller's voice** | natural (OmniHuman) | **best of all** | **The winner (17 Dec, #95).** |

**Why two models beat one.** The models that act well draw lips that are close but not exact; the models that draw
exact lips move the actor badly. So the job is split: OmniHuman films the scene, Sync 3 takes that clip and the
seller's audio and only redraws the mouth. If Sync 3 fails the clip stays as OmniHuman made it and nothing is paid
twice; `FAL_LIPS_MODEL=off` turns it off.

Cost of the winner: OmniHuman ~$0.105/s (Standard) or ~$0.16/s (HD), plus Sync 3 ~$0.13/s.

## 2. The cost problem, and the fix: one model per kind of scene

An ad made only of talking scenes was too expensive. The fix was to **cut the script into kinds of scenes and give
each kind its own, cheapest-enough model** (`services/scenario.py`):

| Scene kind | What it is | Model | Price |
|---|---|---|---|
| Talking | the actor speaks to the camera, up to ~12 s | OmniHuman + Sync 3 | $0.24–0.29 /s |
| Product shot ("broll") | the product with the seller's voice over it, no lips needed, up to 10 s | Kling 2.5 Turbo, filmed between two images | ~$0.07 /s |
| Pictures | actor, place and scene | Nano Banana 3 | ~$0.08 each (was $0.15 with Nano Banana Pro) |

More savings that came from the same idea:

- **Consecutive talking sentences are merged** into one clip (one call, one actor) instead of one clip per sentence.
- **The place and the actor are made once**; every other scene reuses them for free.
- **A product shot starts from the last frame of the talking clip before it**, so no new picture is paid.
- **Nothing is paid twice.** A result the provider already billed is collected, not ordered again. A step's credits
  are set aside before it starts and given back if it fails.
- **Pictures are checked before videos are paid.** A cheap picture is compared with the product's photos first
  (the Inspector), because a wrong picture would waste the video made from it.
- **Cheaper providers behind the same model**: OmniHuman on BytePlus is 25–33 % cheaper than on fal, with fal as the
  automatic backup (`AI_ROUTES`).
- **Right model for each text job.** The chat assistant moved from Sonnet to Haiku 5.5: as good on the same messages,
  faster, about 20× cheaper (#54). The expensive model (Sonnet 5.5) is kept only where it matters: directing the ad.

Result: a 25-second ad (3 talking scenes, 2 product shots) is about **235 credits ≈ $4–5** at list prices, if every
shot works first time.

## 3. The agents: from one prompt to a production crew

Early on, one text AI wrote the scenes and the prompts. The product often looked wrong in the pictures. We moved to **one AI role per decision, like a real shoot** (#90, `services/crew.py`):

| Role | Decides | Can't change |
|---|---|---|
| **Copilot** (the writer) | chats with the seller, turns an idea or speech into scenes; the seller approves any words it writes | |
| **Product look** | what is sold, where it is worn, its details and strengths, read once from the photos | |
| **Director** | the whole ad at once, shot by shot: feeling, eyes, hands, body, framing, camera move | the words |
| **Cameraman** | turns one shot into the prompt of the picture model and of the video model | what the director decided |
| **Checker** | reads those prompts against the shot and the seller's forms; a problem sends them back once | |
| **Inspector** | compares each made picture with the product's photos before the video is paid | |

The rules that made it work: each role sees only what it needs, a later role can't undo an earlier one, our own
must-haves (the right actor and place, the product as in its photos, 9:16, no text) are added by **code after the
AI**, and the work is cached so a shot is directed again only when its scene, the product or the instructions change.
If a role fails, the scene's fields are used as typed: **a picture is never refused because of an AI.**

Problems this solved: clothes held up instead of worn, a vague place name making the AI guess, the framing hiding the
product, and prompts going stale after the seller edited a scene.

## 4. The UX: layers instead of prompts

Sellers can't write prompts, and "repeated patterns" tools all look alike. We made **the ad a timeline of layers**
(decisions 009, `docs/vision/ai-video-editor.md`) like a video editor, where the AI makes the footage:

- **Each scene holds its own layers**: words, actor, action (the "scenario"), place, product. The seller fills what
  they care about in plain words; the prompts are **written by the AI at generation time**, never typed or stored
  stale. An edited scene is marked **out of date** with the price to redo it.
- **Nothing is required up front.** An empty ad shows one button: *Add product photos*. Things are asked only when an
  action needs them.
- **Two phases of AI.** Phase 1 turns an idea or speech plus a length into scenes (asks only if unclear). Phase 2
  makes the prompts from the forms. The chat then asks consent before any paid generation starts.
- **Free changes are seen at once, paid changes show their price first.**
- **Ad formats** (review, offer, look-book…) guide the structure of the script, like the templates Higgsfield teaches.

Problems this solved: forced start with a pasted script, steps locked one after another, and hidden prompts that went
wrong without anyone seeing.

## 5. Not solved yet (honest list)

- Videos can still look a bit **plastic**. A better workflow, not a better model, is the plan.
- **Cinematic quality** is behind pro tools: camera moves are limited to what Kling does between two images.
- The **final editing layer** (on-screen text, end card, ambience, music) is partly built; generation came first.
- **Ruled out: the seller films themselves** (Recast and similar models, which swap the actor into the seller's own
  video). It would give real acting, but a seller who can film the ad doesn't need us. Sellers give photos, words and
  their voice, nothing more.
- **Derja lip-sync** is judged by eye and by Tunisian listeners. A written test set would make it measurable. ⟨to fill in⟩
