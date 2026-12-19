# Copilot: the chat that builds the ad

Copilot is the first thing a seller meets. They add photos, write one sentence in their own words (here, Tunisian
Derja in Latin letters), and Copilot fills the forms, writes the scenes and offers the next paid step. It never
starts anything that costs money by itself.

The screenshots below come from a real run (real AI, no paid step tapped). The product is the Hares baggy from the
[example ad](example-baggy-ad.md).

## What a seller sees

| 1. Empty ad | 2. One sentence is enough |
|---|---|
| ![An empty ad: photos added, a centred chat](assets/copilot/1-empty.png) | ![Copilot fills "what is this ad for" and asks the next question](assets/copilot/2-first-message.png) |

| 3. The scenes are written | 4. A paid step is only offered |
|---|---|
| ![Seven scenes appear on the timeline, with an Undo link](assets/copilot/3-scenes-made.png) | ![A button with the price: nothing starts until the seller taps](assets/copilot/4-paid-offer.png) |

1. With no messages yet, the chat sits in the centre and asks what we are selling.
2. The seller writes in Derja. Copilot answers in Derja, fills the "what is this ad for" card and asks the next
   missing thing, with tap-able answers (chips).
3. After the cards (kind of ad, length, spoken language, quality) it writes the scenes. They land on the timeline
   at once, and a "7 scenes made" chip with **Undo this change** appears.
4. When the next step costs credits (here a new actor, 12 credits), Copilot only shows a button with the price.

## How it works

Copilot is **phase 1** of a two-phase AI. It talks with the seller and fills forms. **Phase 2** is the
[crew](agents.md) (Director, Cameraman, Checker, Inspector), which turns those forms into prompts for the video
models. Copilot never writes a video prompt, so the seller's chat and the model prompts never mix, and prompts stay
on the server.

### The code keeps the order, not the AI

The AI is bad at remembering "what comes next". So the code does. [`services/assistant.py`](../backend/app/services/assistant.py)
works out a **stage** from the ad's state: `photos` → `cards` → `cast` → `scenes` → `review`. A fixed list of
missing fields (`missing()`) says what to ask first. The AI gets the stage and the state on every message and only
has to answer well.

### The AI answers in strict JSON

Every reply follows one JSON schema: a short `reply`, optional `chips`, a list of `changes`, and at most one
`offer`. Each change is one of 16 operations (`set_about`, `set_length`, `set_speech_language`, `set_scenes`,
`approve_words`, `set_words`, `set_scenario`, `set_actor`, `add_scene`, `delete_scene`…). There is no free text
that the code has to guess at.

### The code checks every change

`apply()` validates each change (the length must be 15, 30 or 60, a scene number must exist, a text must fit the
size cap) and **skips anything that doesn't fit**. A wrong AI answer becomes a skipped change, not a broken ad.
Changes land at once, and the previous state is kept for **one step of Undo**.

### Money is never spent by the AI

Pictures, clips, a new actor and a new place are only **offered** as a button with the price. Only the seller's tap
starts them (through the credits hold/capture/release flow). A used offer can't be used twice (#86).

### The seller's words stay theirs

- Words Copilot wrote must be **approved** by the seller before any paid step is offered.
- Words the seller wrote or recorded are kept exactly, never rewritten unless asked.
- Derja rules are in the prompt: real Tunisian (barcha, hedha, tawa, chnowa), not Arabic or French with a
  Tunisian accent.
- Never invent a price (a `[price]` placeholder is used) or a promise.

### Languages

Copilot replies in the language of the seller's last message. Forms use the app's language (French, English,
Arabic). Scene words use the spoken language chosen for the ad.

### Timing the scenes

`_fit()` gives each scene a length from its words (about 2.5 words per second, 2 to 6 s per scene) so the scenes
add up to the ad length. The AI writes the words, the code does the arithmetic.

### Fast and cheap

- **Model:** Haiku 5.5 (`ASSISTANT_MODEL`). It was as good as Sonnet for this job, faster, and about 20 times
  cheaper (#54).
- **Streaming:** `POST /api/projects/{id}/assistant/stream` sends newline-delimited JSON. `partial_reply()` reads
  the reply out of the half-written JSON, so the first words show in about 5 s instead of about 20 s (low reasoning
  effort).
- **Crew head start:** while the seller reads the offer for pictures, `crew.prepare()` already starts the crew in
  the background.
- **Product strengths:** once the product card is done, the strengths the Product look agent found are given to
  Copilot, so its scenes talk about real features.

### Limits

- A daily message limit per account (`ASSISTANT_DAILY`, default 50).
- Size caps on one message, on the history the AI reads back (last 12 messages) and on the ad state it reads (#72).
- The chat is kept per ad in `chat.json`, at most 80 messages.
- A provider error never reaches the browser: the seller sees a translated message.

### In the app

[`frontend/src/app/ad/Assistant.tsx`](../frontend/src/app/ad/Assistant.tsx) is the panel: chips, price buttons,
"changes" chips, Undo, a mic for speaking the message, and a centred layout for an empty ad. Scenes changed by
Copilot glow on the timeline for a moment so the seller sees what moved.

## Test mode

With `MOCK_MODE=1` Copilot gives fixed scripted answers that follow the same stages, so the whole flow can be
tried and tested with no AI call. Tests never call a paid service.

## Related

[The agents](agents.md) · [A real run, prompt by prompt](example-baggy-ad.md) · [Costs and credits](costs-and-credits.md)
