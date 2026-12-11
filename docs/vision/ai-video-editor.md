# An AI video editor for ads, built around an AI director

**In one sentence:** a video editor where **the AI makes the footage**. Sellers start from **whatever they have**, change anything **by dragging, dropping, tapping or talking**, and our **AI director** turns every request into the right prompts.

**Who it's for:**
- **Tunisian e-commerce sellers now:** drop photos, say your text, download.
- **Big brands later:** scenarios, references, a brand kit, several formats.

One editor, used lightly or deeply.

## Why
Found while fixing the pipeline:
- **The start is forced.** A new ad must begin with a pasted script and the paid AI planner. The free "Cut into scenes" exists on the server (`/script/split`) but is no longer on screen, and "+ Add a scene" only appears once a script exists. **Most sellers don't have a script.**
- **Hidden prompts go stale.** The planner writes each scene's prompt once. After the seller edits the words, splits, joins or changes a scene, the prompt is silently wrong. That's how product shots ended up with the vague default and the "giant actor" (#43).
- **Sellers can't ask for what they want:** the actions in a scene, the story between scenes, which product or detail, the outfit, a style, a transition, a fix to one part of a picture.
- **The market** (research below) is split between one-click tools (fast, rigid, all alike) and pro pipelines (powerful, many tools, a lot of skill). Nobody does consistency or Arabic dialects well.

## Principles
1. **Don't force a start.** Meet sellers where they are, then guide them. Only the product photos are required.
2. **Simple by default, deep only when asked.** "I only have my speech, make someone say it" is the main path. Nothing advanced appears until the seller reaches for it. **The automatic first draft has to be good:** most sellers stop there.
3. **No forms.** Drag, drop, tap, talk.
4. **The AI is a helper, never forced:** prepare my ad, suggest a shot, write the text, improve a block. Each is optional and shows its price. A seller can build everything by hand.
5. **Consistency first:** the same actor, outfit and place in every shot, unless asked otherwise.
6. **Cheap drafts first, full quality at the end**, so trying things stays affordable.

## The mock-ups

### 1. One door: "show us your product"
![The one door](img/1-one-door.png)

- **Only the photos are needed.** The seller adds whatever else they have, by writing or speaking: a price, an offer, an idea, their text.
- **Other ways in are optional:** I have my text · start from a model · paste a product link · make it like this ad · empty timeline.
- **The AI asks only for what's missing,** 2 or 3 tap-to-answer bubbles at most.
- **Everyone lands on the same editor,** with a first draft to react to.

### 2. The editor
![The editor](img/2-editor.png)

- **The preview, the library** (photos, actors, places, music, text), and **the selected block's panel** with its chips and takes.
- **The timeline** with its rows: text, video, actor, place, voice, sound.
- **A suggested "ghost" block** to keep or throw away.
- **The talk bar** for asking anything, in Derja, French or Arabic.
- **A guide on top** for beginners ("2 steps left"), and the **draft / final** switch.

### 3. Drag, drop, tap, mark
![Drag drop tap mark](img/3-drag-drop-tap-mark.png)

- drag a product photo, an actor or a place onto a block
- drop a reference picture: "like this"
- tap a chip to pick another
- circle a part of the preview and say what to change: only that part is remade (Nano Banana 3 accepts a mask)

### 4. Talking to edit
![Talking to edit](img/4-talk-to-edit.png)

The AI director turns a request into **changes to the shot's brief**, says back in plain words what it changed, and shows the price before anything is paid for. It **only fills what's empty** and **never overwrites the seller's choices**.

### 5. On a phone
![Phone](img/5-phone.png)

The same actions, made for one hand: the preview on top, the shots below, the mic within reach, and chips in a sheet that slides up.

### 6. How the picture and video prompts are built
![How prompts are built](img/6-how-prompts-are-built.png)

### 7. Simple by default
![Simple by default](img/7-simple-by-default.png)

## The core: briefs, the AI director, the prompt builder

**Each shot has a brief:** product, detail, framing, place, actor, outfit, action, movement, mood. Every line remembers **who set it**: the AI, or the seller by choosing or in their own words.

**The seller can ask at three levels:**

| Level | Examples |
|---|---|
| The whole ad | a scenario, an idea, a style, a reference ad ("like this ad") |
| One shot | actions ("he picks up the bag and smiles"), the words, a framing, a reference picture |
| Inside a picture | circle a part and say what to change |

They can ask by **choosing, writing, speaking in Derja, uploading pictures, or writing their own prompt** (experts).

**The AI director:**
1. understands the request
2. finds the right level
3. fills the brief, only what's empty, never overwriting the seller's choices
4. keeps the actor, outfit and place consistent, and **the story between shots** (what the actor holds, where they are)
5. says back what it changed

**The prompt builder** turns a brief into the **picture prompt** and the **video prompt** at the moment they're made:
- the ad's look, plus the shot, plus our quality rules (same person, exact product, true scale)
- **written for each model:** OmniHuman wants an acting direction, Kling a camera move and things to avoid
- **prompts are never stored, so they can't go out of date.** The prompt actually used is saved **with each picture and video**, for support.
- **a seller's own prompt** replaces the picture or video part of a shot, and our quality rules still apply

## What sellers can't ask for today (to add, the first five first)
1. **Actions per scene** (admin-only today)
2. **The story between scenes:** each scene is made separately, and nothing carries an object or a moment from one to the next
3. **Which product and which detail**, and **the outfit** (#40)
4. **Transitions and music:** one global setting today, and music off by default
5. **Fixing one part of a picture:** today only the whole picture can be redone

Then:
- props and a second person in a scene
- the style and look, with reference pictures
- one colour grade for the whole ad
- sound effects at a moment
- text and subtitle styles
- versions of a scene or of the hook
- other formats (1:1, 16:9)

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
- **The one door is right.** Add **a product link** and **"make it like this ad"** as ways in.
- **Stills before video, with cheap drafts.**
- **The library becomes @-able elements,** with **products** added.
- **Consistency and Derja are our chance to stand out:** the seller's **own voice** and our own Derja tests.
- **Tailor each ad to the product**, not a fixed template.

**References:**
- Higgsfield: [AI product videos without a studio](https://higgsfield.ai/blog/ai-product-videos-no-studio) · [how to make AI UGC videos](https://higgsfield.ai/blog/how-to-make-ai-ugc-videos) · [Marketing Studio](https://higgsfield.ai/blog/new-marketing-studio-higgsfield) · [test: Ad Reference vs URL to Ad](https://www.skool.com/ai-video-generator/i-tested-higgsfield-ad-reference-vs-url-to-ad-for-ai-ugc-ads)
- LTX Studio: [how to create ads with AI](https://ltx.studio/blog/how-to-create-ads-with-ai) · [consistent characters (Elements)](https://ltx.studio/blog/how-to-create-a-consistent-character) · [storyboard generator](https://ltx.studio/blog/ltx-storyboard-generator-update)
- Creatify and Arcads: [Creatify vs Arcads](https://creatify.ai/compare/arcads) · [Arcads review](https://filmora.wondershare.com/video-editor-review/arcads-review.html)
- [Dreamina: from campaign brief to video draft](https://dreamina.capcut.com/ai-video/best-ai-video-tool-for-marketers-in-2026)
- Problems: [why AI ads look fake (Creatify)](https://creatify.ai/blog/why-ai-generated-ads-look-fake) · [limitations of AI video generators (Predis)](https://predis.ai/resources/limitations-of-ai-video-generators/) · [Tom's Guide](https://www.tomsguide.com/ai/ai-ads-have-a-new-problem-this-creative-content-expert-says-they-could-make-consumers-question-the-product-itself) · [Marketing Dive](https://marketingdive.com/news/consumer-perceptions-generative-ai-in-marketing-openai-sora/735761) · [Arabic lip-sync (vidau)](https://www.vidau.ai/newblog/best-ai-avatar-services-multilingual-marketing-2026/)

Most sources are the vendors' own blogs: their claims about themselves are marketing.

## Building on what exists
**The studio's timeline is already an editor's timeline** (`frontend/src/app/ad/Studio.tsx`):
- rows for text, video, actor, place, voice and music
- blocks as wide as their seconds, with thumbnails and waveforms
- neighbouring scenes with the same actor or place shown as one block
- "+" between scenes, dragging to reorder, clicking a block to open its tool
- playing with a moving play head, status markers, keyboard and phone layouts

**The path,** each step shipped on its own:
1. **The studio from the first step** (#23, reframed): everyone works on the timeline from the start.
2. **Unlock editing:** any block, any time. Today steps open in order (`reachable`); they become a checklist guide.
3. **Drag and drop onto the rows:** actors and places first (the server actions per scene already exist), then product photos and reference pictures.
4. **One block panel with chips** (the brief), replacing the per-step side panels.
5. **The talk bar:** the AI director, by text first, then voice.
6. **Cheap drafts, ghost blocks, marks on the preview.**

**A quick win, now:** put the free **"Cut into scenes"** back next to "Let's plan the scenes", and show **"+ Add a scene"** on an empty script.

## What it changes in other tickets
- **#23** becomes step 1 of the path, not obsolete.
- **#20:** Remotion for the live preview, and "editing by talking" **is** the AI director.
- **#41:** sellers see briefs and choices, never raw prompts (except an expert option); prompts aren't stored.
- **#40:** solved by the outfit line of the ad's brief.
- **#18:** don't migrate the Script and Scenes steps (they'll be replaced); build the editor with shadcn.
- **#24 Safety goes before** reference pictures and free prompts are opened to sellers.
- **#37** is easier, because the builder already writes for each model.
- **#29 / #19:** cloning an ad means copying its briefs.

## Questions to settle
1. **Ask 5–10 real sellers** what they'd give us to make their ad, and try a clickable mock-up with them.
2. **Draft quality and price:** which models for drafts (P-Video 480p, Nano Banana 3 at 1K), and what a draft costs in credits.
3. **The first draft's quality** from speech alone: what the AI director must decide well (actor, shots, close-ups, rhythm).
4. **On phones:** which actions, and which ones only on a computer.
5. **The order of the new tickets:** briefs and the prompt builder (the foundation), the AI director, the one door, drafts, references and marks, phones.
