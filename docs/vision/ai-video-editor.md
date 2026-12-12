# An AI video editor for ads

**In one sentence:** a real video editor (tracks, clips, a timeline) where **the AI makes the footage**. Sellers start on an empty timeline, add scenes and the layers they want **by hand or by asking the AI**, and nothing has to be filled in: what's left empty, the AI or our defaults decide.

**Who it's for:**
- **Tunisian e-commerce sellers now:** drop the photos, tap "Make the ad for me", export.
- **Big brands later:** every scene, track and transition chosen by hand, with references and a brand kit.

One editor, used lightly or deeply.

## Why
Found while fixing the pipeline:
- **The start is forced.** A new ad must begin with a pasted script and the paid AI planner. The free "Cut into scenes" exists on the server (`/script/split`) but is no longer on screen, and "+ Add a scene" only appears once a script exists. **Most sellers don't have a script.**
- **The steps are locked.** Each of the 7 steps opens only once the ones before it are done (`reachable` in `frontend/src/app/ad/model.ts`).
- **Hidden prompts go stale.** The planner writes each scene's prompt once (`image_prompt`, `motion_prompt`). After the seller edits the words, splits, joins or changes a scene, the prompt is silently wrong. That's how product shots ended up with the vague default and the "giant actor" (#43).
- **Sellers can't ask for what they want:** the actions in a scene, the story between scenes, which product or detail, the outfit, a transition, a sound at a moment.
- **The market** (research below) is split between one-click tools (fast, rigid, all alike) and pro pipelines (powerful, many tools, a lot of skill). Nobody does consistency or Arabic dialects well.

## Principles
1. **The timeline is the start.** No form, no steps: everyone lands on the editor. #30 asked "steps, editor, or both?": the answer is **the editor only**, with the AI assistant as the guide.
2. **An editor's layout, built from what we have:** the **Inspector on the left** with each layer's card **in today's style** (the studio's cards: "Who plays scene 3", the actors to pick, "Every scene"…), the preview in the middle, the **assistant on the right as a chat**, the timeline below. Sellers already know CapCut.
3. **Nothing has to be filled in, nothing is asked up front.** An empty part uses the AI's choice or our default. Each thing is asked **only when an action needs it** (product photos before the first picture, the words before a voice, the brand at export), and a short **"what's left"** line in the top bar replaces the step bar.
4. **Flexible:** add or delete scenes, add a layer to one scene or several **from the layer bar on top of the timeline**, delete it, by hand or by asking the AI. Transitions come later.
5. **The AI is a helper, never required.** It proposes changes; the seller applies or cancels them, and anything can be undone. A seller can build everything by hand.
6. **Each scene relies on its own layers.** The same actor, outfit and place across scenes is simply one clip covering several scenes; the same layers give the same prompt. **Relations between scenes** (transitions, what carries over from one scene to the next) **come later.**
7. **Free changes are seen at once, paid ones show their price first.** Text, sound, music and cut effects play live in the preview. A change that needs a new picture or video marks the scene "out of date" with the price; **nothing is remade until the seller presses Redo.**

## The mock-ups
Wireframes in the brand colours, with simple figures instead of faces. Their sources are in [wireframes/](wireframes/).

### 1. The editor
![The editor](img/1-editor.png)

- **The Inspector** (left) shows **the card of the selected layer, in today's style**, under a path: **Ad › Scene 3 › Actor**. The Actor card is today's "Who plays scene 3" with the actors to pick, "+" for a new one and "Every scene". **"Ad"** opens the **Ad card**: today's Product card (the product photos, what you sell, the price or offer, the brand) plus **the ad's story** (the format: try-on, review, unboxing, offer; and a few sentences the AI writes and the seller can change). Actors, places and product photos are chosen inside the cards: no separate media panel.
- **The preview** in the middle, live for everything that costs nothing.
- **The assistant** (right), as a chat: requests in, proposals with **Apply / Cancel** out, and **Undo**.
- **The timeline:** the **layer bar** on top ("+ Speech, + Actor, + Action, + Place, + Product, + Text, + Sound, + Music, + Transition"); the Video track holds the scenes; every other track holds clips over the scenes they apply to, with a **"+"** in the scenes that don't have that layer yet. Transitions are a vertical layer between scenes, like Canva's (later, see 4).
- **The top bar** says what's left before export: "2 things left: words for scene 2 · your brand for the end card". Each item opens its card (#57).

### 2. The start: an empty timeline and the assistant
![The start](img/2-start.png)

- **No door, no form.** The assistant greets the seller: "Drop your product photos and tell me about your ad".
- **The old ways in become chips** in its first message: Make the ad for me · I have my text · I'll record my voice · Try-on · Review · Unboxing · Offer.
- **It asks only for what's missing,** 2 or 3 questions at most, with answers to tap.
- **Building by hand works the same:** drop photos on the Video track or in the Product card (left), "+ Add a scene", type or record the speech. Then add layers to the scenes from the layer bar.

### 3. Scenes, tracks and clips
![Scenes, tracks and clips](img/3-tracks-clips.png)

**A scene** is a clip on the Video track. **Each layer is a clip on its own track,** over the scenes it applies to.
- **To add one:** select a scene (or several) and tap the layer in the **layer bar** on top of the timeline. The clip is added to those scenes and **its card opens in the Inspector**, ready to fill, in today's style. A layer already on the timeline also shows a **"+"** in the scenes that don't have it.
- **To cover more scenes:** stretch the clip, or use "Every scene" in its card (as today's Actor and Place cards do).
- **To remove it:** delete the clip in that scene. A track goes when no scene uses it any more.

There are **two kinds of track**, because our footage is made one scene at a time:

| Kind | Tracks | Its clips | Changing one |
|---|---|---|---|
| **Make the picture** | Actor, Action, Place, Product, Shot… | **snap to scene cuts**: a place can't change halfway through a scene | marks only the scenes under it "out of date", with the price to redo |
| **Added at the end** | Speech, Text, Sound, Sound effects, Music, cut effects, colour grade | **free in time**: a whoosh at 0:10.2, a label on the price word | costs nothing, plays at once in the preview |

**Speech sets a scene's length,** as today. A scene without speech has the length the seller drags.

**The layers** are our features, each one built, tested and priced by us:

| Layer | What it holds | Today |
|---|---|---|
| Speech | the words, the voice (their own or an AI voice) | ✅ |
| Actor | who is in the scene, the outfit | ✅ (the outfit is in the planner's sheet, #40) |
| Place | where, and the spot in it | ✅ |
| Product | which product, which detail | ✅ (written by the planner only) |
| **Action** | what he does and the mood; the starting pose (written by the AI, editable). In a product shot, what the hand or the product does | ✅ the planner writes it (`action`, `pose`, `emotion`); sellers can't change it today (admins only) |
| Shot | framing, camera move | ✅ |
| Text | labels, subtitles | ✅ |
| Sound | the place's ambience | ✅ |
| Music | the music, where it changes | ✅ (one track, off by default) |
| Transition | the story link and the cut's look, between two scenes | later: see 4 |
| **Sound effect** | a sound at a moment | 🆕 |
| **Colour grade** | one look for the whole ad | 🆕 |
| Later | props (what is held or nearby), second person, style from a reference picture, weather, a pet, fixing one part of a picture | 🆕 |

Each layer is one definition: what a clip holds (text, a picture, a sound, a few choices), which kind of track it is, its card, and **the tested English sentence it adds to each model's prompt**. A new layer is mostly a definition, a card and tests, not new pipeline code. **The shot** (framing, camera move) stays in the scene's own card, as today.

**The Action card:** chips for common actions (points at the product · shows the fabric · turns around · walks toward the camera · picks it up · opens the box · smiles to the camera) or free text, a mood, and the starting pose. At most two actions per scene; the card warns when it's too much for the scene's length, or when it asks for what the models do badly (hands handling small objects, fast spins). **The ad's story** in the Ad card guides the actions; when the seller changes the story, the assistant *proposes* new actions (Apply / Cancel) and never touches an action the seller wrote.

**An idea for later: layers sellers define themselves.** We can't think of every layer sellers will want. One day a seller could add a layer of their own, explain its purpose ("my dog sits next to the actor"), and the AI would write its definition: what it holds, which parts of the prompts it feeds, its sentence for each model. Not planned yet; it needs the assistant and safety (#24) first.

### 4. Transitions: the links between scenes
![Transitions](img/4-transitions.png)

**Later.** For now each scene relies on its own layers, and today's built-in links stay as they are (below). Transitions come as their own step.

**A transition is a layer too, but vertical:** it sits between two scenes and runs across every track, like transitions in Canva. Tap it and its card opens in the Inspector. Nothing chosen: a plain cut.

A transition has two parts:
- **The story: how the next scene follows.** It changes how that scene is made.
- **The cut's look:** cut, fade, slide, zoom, whip. Added when the video is put together (FFmpeg's `xfade`, which `assemble.join_command` already uses for the end card): **always free.**

| Story link | Example | How the next scene is made | Cost |
|---|---|---|---|
| **Continues** | he points down → close-up of the pants | starts from the last frame of the scene before | free; waits for that scene's video |
| **Carries over** | he picks up the bag → next scene he holds it | "what carries over", written on the transition, goes into its prompt | free |
| **Same take** | two talking scenes, one speech | the same picture, another framing | saves a picture |
| **New moment** | "and at home…" | nothing carried over | free |
| **Before / after** | old outfit → new outfit | the same framing, a different state | free |
| **Reveal** (later) | "look at this" → the product appears | a video that ends exactly on the next scene's first picture | one more clip; needs a video model that takes a last frame |

**Today these are hidden rules:** a product shot after a talking scene starts from its last frame (`credits.follows_talking`, `generators._last_frame_before`, one global switch `CHAIN_PRODUCT_SHOTS`), talking scenes in the same place share one picture (`credits.shares_anchor`), and every cut is hard except into the end card. The transition makes them visible and editable, scene by scene.

### 5. The AI assistant
![The AI assistant](img/5-assistant.png)

- The seller asks **in Derja, French or Arabic**, by writing or (later) speaking, and can attach pictures.
- **The assistant answers with changes to the timeline,** never with prompts: add, move or delete a scene, place, stretch or fill a clip, set a transition. **The same changes the hand makes,** so there is one code path and one undo.
- **Its changes show as dashed clips** on the timeline, with a summary and the price, and **Apply** or **Cancel**. The summary is **written by code from the changes themselves**, so it can't say something that won't happen.
- **Apply only changes the timeline.** Making the pictures and videos is still Redo, with its price.
- **It only touches what it's asked about.** "Scene 2 shows the pocket" changes scene 2's product clip and nothing else.

### 6. On a phone
![On a phone](img/6-phone.png)

The same editor, the way CapCut works on a phone: the preview on top, the timeline under it, a tool bar at the bottom (+ Scene, Text, Actor, Place, + Layers, Transition, Ask). Tapping a clip slides its card up from the bottom; the assistant is a sheet with the mic under the thumb.

### 7. How the pictures and videos are made
![How the pictures and videos are made](img/7-how-made.png)

**The prompt builder** (`backend/app/services/prompts.py`, which already does half of this) turns **one scene's layers** into its **picture prompt** and **video prompt**, at the moment they're made. Code does the frame (the slots, our rules, the references, each model's limits); a small AI call writes the English of each slot from the seller's fields.

1. **Each input is tidied once, when it's entered.** Chips are stored as codes (`close`, `slow push-in`), each with a tested English sentence. Free text is stored as the seller typed it, in their language: **only the fields the cards show are stored**, no English copy. Pictures get a role (face, product, place, prop). Safety (#24) checks free text and pictures before they can reach a model.
2. **Gather the layers covering the scene,** and write each slot's English from them with a cheap AI model (chips arrive as their tested English sentence, free text as typed). About $0.001 a call, next to $0.04 for a picture.
3. **Settle conflicts by fixed rules:** the scene's own layers, then the ad's story, then our defaults. A conflict is shown in the card, never decided silently.
4. **Fill fixed slots for each model:**
   - **Picture (Nano Banana 3):** who, wearing, where, light (the "sheet", built from the scene's Actor and Place layers) · what we see (product and detail, the starting pose) · framing · our quality rules (same person, exact product, true scale). References: the scene actor's face, the product photos, the place photo.
   - **Talking video (OmniHuman):** the meaning of the words in English, the mood, what he does. The sound is the recorded voice.
   - **Product video (Kling):** the camera move and what moves, plus things to avoid.
5. **Respect each model's limits** (prompt length, number of references): each layer's sentence stays short; the lowest-priority parts go first. The real limits are to measure.

**Languages:** sellers see and type in their language; **the models always get English**, because Kling and OmniHuman barely understand Derja and our quality rules are tested in English. The English is written only when a picture or video is made.

**Never stored, never stale:** the prompt and references actually used are saved with each picture and video, in the usage log (one row per model call). Each picture and video keeps a short fingerprint of the layers that made it; **when the layers no longer match, the scene is "out of date"**, shown with the price. Nothing is remade by itself.

**An example, scene 3 (a product shot):** Actor Amine · Place Courtyard, La Marsa · Product T-shirt, photo 1, "the cotton, a hand pinching it" · Shot close-up, slow push-in. The picture prompt reads: *"Character: young Tunisian man, 25. Wearing: black t-shirt… Place: a courtyard in La Marsa. Light: warm late-afternoon sun. Close-up of the cotton of the T-shirt, a hand pinching it, close-up shot. The product fills most of the frame… The person must be exactly the same person as in the first reference image… Any clothing or product shown must match the product reference images exactly…"*, sent with Amine's face, product photos 1–3 and the courtyard photo.

### 8. Simple by default
![Simple by default](img/8-simple.png)

The shortest path: drop the photos (one sentence if they like), tap **Make the ad for me**, answer at most 2 or 3 questions, and the assistant fills the timeline. A **"What I chose for you"** card lists its choices (actor, place, scenes, text, music); each "change" opens that clip. Most sellers will stop there, so **the assistant's first draft has to be good.**

## The data: the ad as a timeline
Still one record per ad (decision 008), in the `state` JSON. The full shape is in [decision 009](../decisions/009-the-ad-as-a-timeline.md) (#47); the idea:

```json
"shape": 2,
"ad": {"photos": ["…"], "info": "…", "brand_id": 3, "format": "try_on", "story": "…"},
"scenes": [
  {"id": "s3", "kind": "broll", "secs": 4,
   "layers": {
     "actor":   {"actor": "a1"},
     "product": {"photos": [1], "detail": "the cotton"},
     "action":  {"chips": ["shows_fabric"], "mood": "proud"},
     "speech":  {"text": "qmach coton…"},
     "sfx":     [{"at": 0.2, "sound": "whoosh"}],
     "music":   {"file": "upbeat"}
   },
   "made": {"picture": {"file": "…", "hash": "…", "usage_id": 1234}, "video": {"…": "…"}}}
]
```

- **Scenes have ids,** not positions, so jobs and files follow a scene when it moves.
- **Each scene holds its own layers** and what was made for it. Moving, deleting or splitting a scene takes its layers with it; nothing else changes.
- **The timeline draws neighbours with the same value as one long clip** (the same actor over every scene shows as one bar). "Every scene" or stretching a clip copies the layer into those scenes.
- **Text and sound effects sit at a moment in their scene** (`at`, in seconds), so they move with it.
- **Only the fields sellers see are stored,** as they typed them, in their language. The AI fills the same fields when asked. The English prompt is written when a picture or video is made.
- **The full prompt used goes to the usage log** we already have (one row per model call, with its cost and request id), not into the ad. The ad keeps only a short fingerprint of the layers that made each picture and video, enough to know when a scene is out of date. The ad stays small however many times scenes are redone.
- **A shape number** (`shape`, since `version` already counts the row's saves): old ads are upgraded when read, no big migration.
- **Layer definitions live in code,** since we write and test them. Undo is kept in the browser during the session.
- **Transitions (later)** will belong to a pair of scenes: the only thing stored between scenes.
- **Old ads are upgraded when read:** each line and scene becomes a scene with its layers; the planner's sheet becomes the outfit and spot in every scene; `image_prompt` and `motion_prompt` become the product detail, the starting pose and the action.
- **No prompts in the data the browser receives** (#41): it gets choices, not prompts.

## What changes in the code
**Back end**
- `services/scenario.py`: the planner fills clips (it already returns meaning, action, pose, product, details, shot, camera, setting and a sheet) instead of writing `image_prompt` and `motion_prompt`.
- `services/prompts.py` becomes the prompt builder: it reads a scene's layers.
- `services/generators.py` and `services/jobs.py`: build the prompt at the last moment, save it in the usage log with the result.
- `services/projects.py`: the timeline, its changes (add, move, delete, fill) and the upgrade of old ads; `view()` says which scenes are out of date and what redoing them costs.
- `services/assemble.py`: sound effects and the colour grade (the cut effects later, with transitions).
- What each action needs, and the "what's left" line (#57).
- New: the layer definitions, the assistant (one AI call that returns changes, checked by code), the summary written from the changes.

**Front end**
- The 7 steps, `STEP_KEYS` and `reachable` go: there is only the editor.
- `frontend/src/app/ad/Studio.tsx` grows into the editor. **Today's cards stay** (`steps/Cast.tsx`, `steps/Voice.tsx`, `steps/Scenes.tsx`, `steps/Product.tsx`): they move to the Inspector on the left and are chosen by the layer clicked, not by the step. New: the layer bar, the "+" per scene, the Ad card with the "Ad › Scene › Layer" path, the Action card, stretching and snapping, undo, and the assistant's chat on the right. The neighbouring blocks it already merges become real clips covering several scenes.
- The live preview: Remotion's player, if #20's check says yes.
- Built with shadcn (#18); the old Script and Scenes steps are not migrated.

**What stays:** the models, the voice conversion, the lip-sync, the credits and their prices, the job queue, and FFmpeg for the final video.

## What others do (research, 2026-12-12)

| Way | Tools | Input | Output |
|---|---|---|---|
| One click from a product | Higgsfield Marketing Studio, Creatify ("URL to video") | product photos or a product link, a template, optionally an avatar, a hook, a setting | a finished ad in minutes |
| Script first, AI actor | Arcads | a short script (about 400 characters), an actor from a library | a talking-head "UGC" video |
| "Make it like this ad" | Higgsfield Ad Reference | a reference ad and the product | an ad in the same style, with more control |
| The pros' pipeline | Nano Banana, Kling, Veo, LTX Studio, then an editor | a brief, then prompts (often written with Claude or ChatGPT), **stills first**, then video | the most control, the most work |

**Patterns:**
- **Pictures first, video after.** One case study says the storyboard mattered more than the video tool.
- **Saved, reusable references:** LTX Studio's "Elements" are characters, products and places saved once and **@-tagged** in prompts across shots.

**Problems people report:**
1. **Consistency**, the number one issue: faces and products drift between shots, because models have no memory of earlier clips.
2. **Lip-sync drift** on longer lines; one popular model cuts audio after 14.8 s.
3. **Arabic lip-sync trails Romance languages**, and **no source tests Tunisian, Moroccan, Egyptian or Gulf dialects**.
4. **"It looks fake":** uncanny faces and hands. AI ads were rated more annoying, boring and confusing (Marketing Dive), and can make customers doubt the product (Tom's Guide).
5. **The hidden cost of retries:** one creator needed 58 tries for 4 usable seconds; an approved clip costs 3–4× its sticker price.
6. **Everything looks the same** with templates.
7. **Turning a brief into prompts is a skill.**
8. **Juggling many tools.**

**For us:**
- **One editor, many ways in:** the assistant's chips replace a separate start screen. Later: **a product link** and **"make it like this ad"**.
- **Stills before video, with cheap drafts.**
- **Clips covering several scenes** are our answer to consistency, and the library (actors, places, later products), picked inside each layer's card, is what fills them.
- **Consistency and Derja are our chance to stand out:** the seller's **own voice** and our own Derja tests.
- **Tailor each ad to the product**, not a fixed template.
- **Price every redo before it's made,** and remake only what's out of date: the answer to the hidden cost of retries.

**References:**
- Higgsfield: [AI product videos without a studio](https://higgsfield.ai/blog/ai-product-videos-no-studio) · [how to make AI UGC videos](https://higgsfield.ai/blog/how-to-make-ai-ugc-videos) · [Marketing Studio](https://higgsfield.ai/blog/new-marketing-studio-higgsfield) · [test: Ad Reference vs URL to Ad](https://www.skool.com/ai-video-generator/i-tested-higgsfield-ad-reference-vs-url-to-ad-for-ai-ugc-ads)
- LTX Studio: [how to create ads with AI](https://ltx.studio/blog/how-to-create-ads-with-ai) · [consistent characters (Elements)](https://ltx.studio/blog/how-to-create-a-consistent-character) · [storyboard generator](https://ltx.studio/blog/ltx-storyboard-generator-update)
- Creatify and Arcads: [Creatify vs Arcads](https://creatify.ai/compare/arcads) · [Arcads review](https://filmora.wondershare.com/video-editor-review/arcads-review.html)
- [Dreamina: from campaign brief to video draft](https://dreamina.capcut.com/ai-video/best-ai-video-tool-for-marketers-in-2026)
- Problems: [why AI ads look fake (Creatify)](https://creatify.ai/blog/why-ai-generated-ads-look-fake) · [limitations of AI video generators (Predis)](https://predis.ai/resources/limitations-of-ai-video-generators/) · [Tom's Guide](https://www.tomsguide.com/ai/ai-ads-have-a-new-problem-this-creative-content-expert-says-they-could-make-consumers-question-the-product-itself) · [Marketing Dive](https://marketingdive.com/news/consumer-perceptions-generative-ai-in-marketing-openai-sora/735761) · [Arabic lip-sync (vidau)](https://www.vidau.ai/newblog/best-ai-avatar-services-multilingual-marketing-2026/)

Most sources are the vendors' own blogs: their claims about themselves are marketing.

## The path
Each step ships on its own. The data comes before the editor, because in an editor the data is most of the work: an editor built on today's `lines` and `scenes` would be built twice.

| # | Step | Ticket |
|---|---|---|
| 0 | **Quick win:** "Cut into scenes" back on screen, "+ Add a scene" on an empty script | #46 |
| 1 | **Write the timeline's data shape** (scenes, tracks, clips, transitions) | #47 |
| 2 | **Check Remotion** on one real ad converted to that shape: preview only, preview and rendering, or not at all | #20 |
| 3 | **Store each ad as a timeline,** upgrade old ads when read | #48 |
| 4 | **The prompt builder reads the clips;** the prompt used saved with each result; out-of-date marks. Sellers see nothing new, but stale prompts are gone | #49 |
| 5 | **The editor's layout:** Inspector (today's cards) on the left, preview, assistant chat on the right, timeline; no more steps | #50 |
| 6 | **Editing the timeline:** scenes, the layer bar, the "+" per scene, stretch and snap, undo | #51 |
| 7 | **Ask only when needed,** and the "what's left" line in place of the step bar | #57 |
| 8 | **The first new layers,** with cards in today's style: Sound effects, Colour grade | #53 |
| 9 | **The assistant makes an ad** from photos on the empty timeline | #54 |
| 10 | **The assistant edits** by request, with dashed clips, Apply and Undo | #55 |
| 11 | **Test speech-to-text on Tunisian Derja** before offering voice (the "I'll record my voice" chip, the mic) | #56 |

**Later:** transitions and relations between scenes (#52), layers sellers define themselves, cheap drafts (480p video, 1K pictures), the reveal transition, a second person, style from a reference picture, fixing one part of a picture (Nano Banana 3 accepts a mask), a product link and "make it like this ad" as ways in, other formats (1:1, 16:9).

## What it changes in other tickets
- **#30** (steps or editor?): answered: **the editor only**, with the assistant as the guide.
- **#23** (one layout for the 7 steps): replaced by the editor's layout (#50).
- **#20:** step 2 of the path (the Remotion check), and its "editing by talking" **is** the assistant (#55).
- **#18:** build the editor with shadcn; don't migrate the Script and Scenes steps.
- **#41:** the browser receives choices, never prompts; prompts aren't stored at all.
- **#40:** solved by one Actor clip (with the outfit) covering every scene.
- **#43:** the class of bug (stale prompts) goes away with #49.
- **#24 Safety goes before** sellers' reference pictures and free text reach the models.
- **#37** is easier, because the builder already writes for each model.
- **#29 / #19:** cloning an ad means copying its timeline.

## Risks
| Risk | How we reduce it |
|---|---|
| **Sellers feel lost on an empty timeline** | the assistant open by default, "Make the ad for me" first, the "what's left" line; test with 5–10 sellers before building |
| **The first draft isn't good enough**, and most sellers stop there | test the assistant's builds on real products before launch |
| **Too many layers and choices** | few layers by default; the rest only when added |
| **A big rewrite of the screens breaks what works** | small steps: the data first (sellers see nothing new), the old flow kept until the editor is ready |
| **Upgrading old ads loses data** | upgrade on read, keep the old fields until it's proven, test on real ads |
| **New prompts worse than today's** hand-tuned ones (#43) | compare old and new prompts on the same ads before switching |
| **The phone:** a multi-track editor on a small screen | design the phone layout early |
| **More freedom, more redos, more credits spent** | the price before every redo, nothing remade by itself, cheap drafts |
| **AI calls add up** (the prompt writer, assistant edits) | a cheap model for small tasks, measure the cost per ad |
| **Scenes look less connected** while transitions wait | keep today's built-in links until transitions arrive |
| **Free text and sellers' pictures reach the models** | safety (#24) first |
| **Derja voice input not good enough** | text first; voice after #56 |
| **Remotion doesn't work out** | the #20 check comes early; FFmpeg stays for the final video |

The three to watch first: sellers lost, the first draft's quality, and rewriting without breaking what works.

## Questions to settle
1. **Ask 5–10 real sellers** what they'd give us to make their ad, and try a clickable mock-up of the editor with them, on a phone too.
2. **What the first draft includes:** the timeline only (an AI call: cents), with the pictures on one tap and their price? Or the pictures made at once (looks better, spends credits before the seller has seen anything)?
3. **The first draft's quality:** what the assistant must decide well (actor, scenes, close-ups, actions, rhythm).
4. **Two AI models:** the strong one to build a whole ad, a cheaper one for small edits (they are small and checked by code)? Test both on real sellers' requests.
5. **On phones:** which actions, and which ones only on a computer.
6. **Draft quality and price:** which models for drafts (P-Video 480p, Nano Banana 3 at 1K), and what a draft costs in credits.
