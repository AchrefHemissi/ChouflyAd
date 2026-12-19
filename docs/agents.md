# The agents

chouflyAd does not ask one AI to "make an ad". It works like a small production crew: **each AI role decides one
thing, sees only what it needs, and a later role cannot undo an earlier one.** The roles share one shot list, kept
with the ad. Code, not AI, adds the rules that must never break.

The code is in [`backend/app/services/`](../backend/app/services): `assistant.py` (Copilot), `crew.py` (everyone
else) and `prompts.py` (the rules added by code). Why it is built this way, and what it replaced, is in the
[benchmark](benchmark.md#3-the-agents-from-one-prompt-to-a-production-crew).

## The flow

```mermaid
flowchart LR
  S["Seller<br/>photos + idea or words"] --> C["Copilot<br/>chat: fills the cards and scenes"]
  P["Product look<br/>reads the photos once"] --> D
  C --> D["Director<br/>the whole ad, shot by shot"]
  D --> M["Cameraman<br/>picture + video prompt"]
  M --> K["Checker<br/>sends back once"]
  K --> R["Code adds the must-haves"]
  R --> I["Inspector<br/>checks the picture<br/>before the video is paid"]
  I --> V["Video models"]
```

| Phase | Who | Writes |
|---|---|---|
| 1. Plan | **Copilot** | what the seller sees: the cards, the scenes, the words |
| 2. Make | **Product look, Director, Cameraman, Checker, Inspector** | everything the models need, from those forms |

The seller never sees or writes a prompt. They fill plain-language forms (by chat or by hand); the prompts are
written when a picture or a video is made, so they are never out of date after an edit.

## The roles

| Role | Model (setting) | Decides | Never decides |
|---|---|---|---|
| **Copilot** | Haiku 5.5 (`ASSISTANT_MODEL`) | the cards and scenes: words, kind, scenario, which actor and place | prompts, camera, anything technical |
| **Product look** | Sonnet 5.5 (`DIRECTOR_MODEL`) | what is sold, where it is worn, its details, 1-3 strengths a camera can show | |
| **Director** | Sonnet 5.5 (`DIRECTOR_MODEL`) | for every shot: the feeling, eyes, each hand, body, framing, camera move, light | the words, the actor, the place |
| **Cameraman** | Haiku 5.5 (`PROMPT_LLM_MODEL`) | turns one shot into the picture prompt and the video prompt | adds, drops or changes no idea |
| **Checker** | Haiku 5.5 (`PROMPT_LLM_MODEL`) | lists real contradictions between prompts, shot, facts and the seller's forms | writes nothing new |
| **Inspector** | Sonnet 5.5 (`INSPECTOR_MODEL`) | compares each made picture with the product's real photos | |

All of them answer through OpenRouter into **strict JSON forms** (structured output), so an answer cannot be broken
JSON or an unknown action. Every call is logged on the ad with its role's name and its cost.

### Copilot, the writer

Full story with screenshots: [Copilot](copilot.md).

The chat is the front door of the editor. Code keeps the order of the steps, so the AI never has to remember it:

1. **photos**: asks for the product photos.
2. **cards**: fills every field the seller already told it (the product card, then the video settings: kind of ad,
   length, spoken language, quality) and asks for the first one still missing, like a friend, with 2-4 answers to tap.
3. **cast**: asks whether to use saved actors and places or make new ones.
4. **scenes**: writes every scene complete. If the seller gave their own words they are kept exactly; if Copilot
   wrote them, **the seller must approve them** before anything paid is offered.
5. **review**: changes only what the seller asks, scene by scene.

Rules that matter: Tunisian Derja only (never Moroccan or Algerian), never invent a price (writes `[price]`) or a
promise (delivery, discount, guarantee), talks in the language of the seller's last message, and fills the forms in
the app's language. Copilot can only **offer** paid things (pictures, clips, a new actor); a button with the price
starts them. Every change lands at once with one step of Undo. The chat is free, with a daily limit per account.

### Product look

Reads the product's photos once and says only what they show: what it is, where it is worn (`upper body`, `legs`,
`feet`, `carried`, `not worn`...), every distinctive detail with its exact place, and **1-3 strengths** (a line of
the design, a cut, a closure) with where each begins and ends, so a camera could follow it. Cached for the same
photos, about $0.01.

### Director

Plans **the whole ad at once** so the shots fit together. First it decides the feeling, then **casts one character**:
how the people who buy this product carry themselves (a gym-wear seller gets a planted, square, calm actor, not the
generic influencer with a hand on the hip). Every shot plays that one character. For each shot it returns the first
instant before the action (eyes, both hands, body, face), one to four beats timed to the words, what we see of the
product, the framing, the camera and the light.

Its rules come from what the video models get wrong:

- **Talking shots:** feet planted and facing the camera, eyes always on the lens, few and big gestures (one for a line
  under 5 s), no pointing at low things (the model looks down and the lips are lost). Framing follows where the
  product is worn.
- **Product shots:** never just a zoom. Each shows one strength: `follow` (glide along a line), `reveal` (close, then
  the whole product), `approach` (the whole product, then close) or `action` (the camera is still, the person does one
  everyday thing). Never the same move twice in a row.
- **Always:** hands never pull or stretch the product, nobody turns around and the camera never goes around (the
  back would be invented), no text, no logos, no extra people.

Shots already made are sent back **locked**: the director must keep them and make the others fit.

### Cameraman and Checker

The cameraman writes two prompts in English: an 80-150 word **picture** prompt (who, where, the first instant, the
product, framing, light, "a candid photorealistic vertical phone photo") and a **video** prompt, kept under 1000
characters for the talking model. The spoken words always go by their English meaning, never in Derja.

The checker, "the script supervisor", reads those prompts against the shot, the facts and the seller's forms and lists
only **real** problems: another person, outfit or place, a missing beat, someone looking away from the camera, a hand
pulling the product, a camera that goes around. If it finds any, the cameraman rewrites **once**, with the problems
attached. A regular expression also catches "looks down / glances away" in talking shots, because the lips need a face
that looks at the lens.

### Inspector

After a scene's picture is made and **before its video is paid**, the inspector compares it with the product's real
photos part by part (type, colour, width, every seam, pocket and logo, on each side) and with obvious faults (a hand
with six fingers). It reports a difference as `serious` only if a buyer would say "this is not what I saw in the ad".
A serious difference gives a fix for the next picture and a one-line warning to the seller in French, English and
Arabic. On 7 known pictures Sonnet found a piping drawn up to the waistband with no false alarm, where Haiku saw it
but called it small, so the inspector uses Sonnet. It costs about $0.02 a picture.

## What keeps it reliable

- **Code adds the must-haves after the AI**: the scene's own actor and place, the product exactly as in its photos,
  9:16, no text. Whatever the AIs wrote, these are always there.
- **Nothing is paid twice.** Answers are cached with the ad. A shot is directed again only when its own scene, the
  product or the instructions change; the other shots are shown locked.
- **An AI failing never blocks the seller.** If a role fails or times out, the scene's fields go as typed, and an
  unchecked picture is shown anyway. A picture is never refused because of an AI.
- **Roles are cheap where they can be.** The expensive model only directs and inspects; the chat and the prompt
  writing run on the cheap one (the chat on Haiku was as good as on Sonnet, about 20 times cheaper).
- **Everything is logged by role**, so the cost of the crew on every ad is visible on the admin cost page.

## Try other models

Every role is a setting in `.env`, so the crew can follow the models as they change:

```
ASSISTANT_MODEL=anthropic/claude-haiku-5.5      # Copilot
DIRECTOR_MODEL=anthropic/claude-sonnet-5.5      # product look and director
PROMPT_LLM_MODEL=anthropic/claude-haiku-5.5     # cameraman and checker
INSPECTOR_MODEL=anthropic/claude-sonnet-5.5     # picture checks ("off" turns them off)
```

Any OpenRouter model that reads images works. Test a change on a few real ads before trusting it: the director and
the inspector are the two roles where a cheaper model showed a real loss.
