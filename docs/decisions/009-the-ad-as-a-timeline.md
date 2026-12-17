# 009: Store the ad as a timeline (scenes with their own layers, and what was made)

- **Date:** 2026-12-12
- **Status:** Accepted (built in #48)
- **Ticket:** #47 (part of #44, the AI video editor)

## The problem
Today an ad is a script: `script.lines` (what is said) and `script.scenes` (what is shown), matched by position,
plus a planner's `sheet` and one ad-wide `actor` and `place`. The editor in
[the vision](../vision/ai-video-editor.md) needs something else:

- **Layers per scene.** A seller adds an Actor, a Place, a Product, an Action… to the scenes they choose. Today
  most of this lives in two English sentences the planner writes (`image_prompt`, `motion_prompt`), which sellers
  can't edit and the code can't take apart.
- **Positions break.** Scenes and their jobs are found by number (`scene3`, `pending["scene2_clip"]`). Moving or
  deleting a scene shifts every number after it.
- **Prompts are stored.** `image_prompt` mixes what the seller wants with how we ask the model. When one changes,
  the other goes stale.
- **"Out of date" is guessed.** `made_from` keeps only the actor and the place, so a picture made in one place
  can stay "done" after its scene moves to another. The Hares ad below has exactly that case.

## What we decided
Still one record per ad, in the `state` JSON (decision [008](008-keep-the-ad-in-one-record.md)). Its content
becomes a list of **scenes** with ids. **Each scene holds its own layers and what was made for it.**

### The shape
```json
{
  "shape": 2,
  "id": "…", "owner_id": 1, "name": "…", "name_auto": true, "created": 1795880449.05,

  "ad": {
    "photos": ["uploads/product_1.jpeg"],
    "brand": "Hares", "brand_id": 1,
    "info": "Pack Hares: baggy 49 DT…",
    "offer": "",
    "format": "try_on",
    "story": ""
  },
  "cast": {
    "actors": [{"id": "a1", "from_actor": 1, "image": "images/actor_16.jpg", "options": [], "st": "done", "err": ""}],
    "places": [{"id": "p1", "from_place": 1, "image": "images/place_13.jpg", "name": "", "description": "…"}]
  },
  "settings": {"voice_id": "…", "quality": "standard", "captions": true, "end_card": true},

  "scenes": [
    {"id": "s3", "kind": "broll", "secs": 4, "shot": {"framing": "close", "camera": "slow push-in"}, "subtitles": true,
     "layers": {
       "actor":   {"actor": "a1", "wearing": ""},
       "place":   {"place": "p1", "spot": ""},
       "product": {"photos": [0], "detail": "the side piping"},
       "action":  {"chips": ["shows_fabric"], "text": "", "mood": "proud", "pose": ""},
       "speech":  {"text": "Siwa fel billet de contour…", "recording": ""},
       "text":    [{"at": 0, "text": "Baggy 49 DT", "on_word": ""}],
       "sfx":     [{"at": 0.2, "sound": "whoosh"}],
       "sound":   {"ambience": "gym"},
       "music":   {"file": ""}
     },
     "made": {
       "voice":   {"file": "audio/s3_voice.mp3", "secs": 4, "st": "done", "err": "", "hash": "…"},
       "picture": {"file": "images/s3_0.jpg", "options": [], "st": "done", "err": "", "hash": "…", "usage_id": 812},
       "video":   {"file": "clips/s3_0.mp4", "st": "done", "err": "", "hash": "…", "usage_id": 815}
     }}
  ],
  "transitions": [],

  "final": {"video": "out/ad_3.mp4", "st": "done", "err": ""},
  "take": {"file": "", "new": false, "secs": 0},
  "plan": {"st": "idle", "err": ""},

  "costs": [], "fal_urls": {}, "pending": {}
}
```

### The rules
**Scenes**
- **A scene has an id** (`s1`, `s2`…, never reused in the ad), not a position. The order of the `scenes` list is
  the order on the timeline. Files and jobs use the id: `images/s4_0.jpg`, `pending["s4:video"]`.
- **`kind`** says which model makes the video: `talking` (lip-sync, OmniHuman) or `broll` (Kling). Today's `type`.
- **`secs`:** the length of the voice when the scene has speech, as today; otherwise what the seller drags (3 s
  by default).
- **The shot stays in the scene** (framing and camera move), as in today's scene card.

**Layers: stored in each scene**
- **A scene holds its own layers,** one of each kind at most (`actor`, `place`, `product`, `action`, `speech`,
  `sound`, `music`). `text` and `sfx` are lists: a scene can have several labels or sounds, each at a moment `at`
  (seconds from the scene's start).
- **A scene relies only on its own layers.** Its picture and video are made from them, and nothing else (until
  transitions, #52).
- **The timeline draws neighbours with the same value as one long clip** (the same actor over 9 scenes shows as
  one bar). That is only how it's drawn (#50).
- **"Every scene", or stretching a clip,** copies the layer into each scene it now covers. Each scene keeps its
  own copy, so changing scene 4 alone later is just a change to scene 4.
- **Sound and music** play as one piece across neighbouring scenes with the same value; a new value starts at the
  cut.
- **A missing layer means "the AI decides"** (or "nothing", for music and sounds). That is what "simple by
  default" means in the data.
- **Two kinds of layer,** as in the vision: the ones that **make the picture** (`actor`, `place`, `product`,
  `action`; changing one makes the scene out of date, with the price) and the ones **added at the end** (`speech`,
  `text`, `sfx`, `sound`, `music`; free, seen in the preview). Speech is both: it sets the voice and the
  lip-sync.

**Only what the cards show is stored.** Each field is one a seller can see and change in a layer's card, kept as
they typed it, in their language. The AI fills the same fields when asked (by chat or "Make the ad for me"), in
the seller's language so they can read it. Nothing hidden sits next to them: no English copy, no AI notes, no
prompt. When a picture or video is made, the final English prompt is written from these fields (#49). Chips are
stored as codes (`shows_fabric`), so the seller's language doesn't matter for them.

**The Ad card** is `ad`: the photos, the brand, the product info, the price or offer, the format and the story.
Everything that is about the whole ad and not one scene.

**The ad's own actors and places** are in `cast`. Each has an id that layers point to. One made in the ad keeps
its `options`, `st` and `err` while it is being made, as today's `actor`. One from the library keeps its
`from_actor` / `from_place`.

**What was made** is in the scene's `made`: `voice`, `picture`, `video`. Each keeps its file, its status, and:
- **`hash`:** a short fingerprint of the layers and settings that went into it. When the scene's layers no longer
  give the same fingerprint, the part is "out of date". It replaces `made_from` and catches every change, not just
  the actor and the place.
- **`usage_id`:** the row in the usage log that holds the full prompt, the reference pictures, the model and the
  cost. The prompt itself is **never** stored in the ad: it is written from the layers each time (#49).

**Transitions (later, #52):** `transitions` stays an empty list for now, the only thing that sits between scenes.
A transition will be `{"between": ["s2", "s3"], "kind": "continues", "carries": ""}`. Until then, today's built-in
links keep working: the shared take of talking scenes (`shares_anchor`) and the product shot that continues from
the scene before (`follows_talking`).

**Layer definitions are in code,** not in the ad: which kind of layer, what it holds, its card, and how it is
passed to the prompt writer for each model. An ad only holds the values. Undo is kept in the browser.

**`shape` is the shape's number.** Today's ads have none and count as shape 1. The table's `version` column and
the `_version` key are the row's save counter (for safe saves), a different thing: hence the name.

### When scenes change
Each scene carries its layers and what was made, so most changes touch one scene only.

| What the seller does | What happens |
|---|---|
| **Moves a scene** | it moves with its layers and what was made. Nothing is out of date. Exception until #52: a product shot that continues from the scene before is out of date when that scene changes, because its fingerprint includes that scene's last frame. |
| **Deletes a scene** | it goes, with its layers. Its files stay until the ad is deleted (undo can bring them back). |
| **Splits a scene at a moment** | a new scene after it, with a copy of the layers that make the picture. The speech is cut at the word nearest the moment; text and sounds go to the half they fall in, with `at` shifted. Both halves keep the picture; the voice and the video are cut at the moment: free, no redo. |
| **Adds a scene** | a new id, no layers: the AI decides, or the seller adds them. |
| **Changes a layer** (in one scene, or in several with "Every scene") | only those scenes get a new fingerprint, so only they are out of date, with the price to redo. |
| **Joins two scenes** | later. |

### What the browser gets (#41)
The same record, minus: `fal_urls`, `pending`, `_version` (as today), and every `hash` and `usage_id`. `costs` only for admins, as today. There are no prompts
left to hide: they are never stored.

### From today's fields to the new shape
Old ads are upgraded when they are read (#48). The upgrade is a pure function, tested on real ads, and the old
`script` is kept as `v1` in the record until the editor ships, so nothing is lost if the upgrade has a bug.

**The ad**

| Today | New | Note |
|---|---|---|
| `id`, `owner_id`, `name`, `name_auto`, `created` | same | |
| `photos`, `brand`, `brand_id` | `ad.photos`, `ad.brand`, `ad.brand_id` | |
| `info` | `ad.info` | |
| `format` | `ad.format` | `auto` stays allowed |
| — | `ad.offer`, `ad.story` | new; empty in old ads |
| `voice_id`, `quality`, `captions`, `end_card` | `settings.*` | |
| `place_skip` | dropped | a scene with no Place layer already means "the AI picks" |
| `actor` | `cast.actors[0]` (id `a1`) | `made` kept while unused; `from_actor`, `options`, `st`, `err` kept |
| `places[k]` | `cast.places[k]` (ids `p1`, `p2`…) | |
| `place` (the single place, older ads) | `cast.places[0]` when `places` is empty | then dropped |
| `script.actor_prompt` | dropped | the actor's description comes from the library (#49) |
| `script.sheet.wardrobe` | `layers.actor.wearing` in every scene | |
| `script.sheet.place` | `layers.place.spot` in every scene | |
| `script.sheet.light` | dropped | not a field sellers see; the prompt writer picks the light from the place |
| `script.sheet.ambience`, `ambience` | `layers.sound` in every scene | none when empty |
| `music` | `layers.music` in every scene | none when empty |
| `script_st`, `script_err` | `plan.st`, `plan.err` | the planner's status |
| `take`, `take_new`, `take_secs` | `take.file`, `take.new`, `take.secs` | |
| `final`, `costs`, `fal_urls` | same | |
| `pending["scene3_clip"]` | `pending["s4:video"]` | by id, not position |

**Each line and scene** (line *j* and scene *j* come together; scene *j* gets id `s{j+1}`)

| Today | New | Note |
|---|---|---|
| `scene.type` | `scene.kind` | |
| `line.duration`, `scene.duration` | `scene.secs` | the voice length when there is speech, else `duration` |
| `scene.shot`, `scene.camera` | `scene.shot.framing`, `scene.shot.camera` | |
| `scene.subtitles` | `scene.subtitles` | |
| `line.text`, `line.recording` | `layers.speech` | `rec_secs` goes into `made.voice` |
| `line.converted`, `line.st`, `line.err` | `made.voice` | |
| `scene.cast` | `layers.actor.actor` (a new `cast.actors` entry when it isn't there yet) | none: the ad's actor |
| `scene.place` | `layers.place.place` | `None` means the first place, as today |
| `scene.setting` | `layers.place.spot` | |
| `scene.image_prompt` in a talking scene | `layers.action.pose` | today it holds the planner's pose |
| `scene.image_prompt` in a product shot | `layers.product.detail` | today it holds the planner's detail |
| `scene.motion_prompt` | `layers.action.text` | |
| `scene.emotion` | `layers.action.mood` | |
| `scene.meaning` | dropped | the planner's note on the moment, not a field sellers see; the prompt writer reads the speech |
| `scene.overlay`, `scene.cue` | one entry in `layers.text`: `text`, `on_word` | none when empty |
| `scene.image`, `scene.options`, `scene.st_image` | `made.picture` | |
| `scene.clip`, `scene.st_clip` | `made.video` | |
| `scene.err` | the `err` of the part it is about | |
| `scene.made_from` | dropped | the fingerprint replaces it |
| `scene.line` | dropped | the speech is in its scene |

### One real ad, converted by hand
The local ad `20261128-164049-195b72`, "Hares · Pack Hares": 3 photos, 9 lines and 9 scenes (5 talking, 4
product shots), the library actor 1, two places (a place in Tunis, a Tunisian gym), an empty sheet, no music, the
end card on. Its new shape (speech cut short here):

```json
{
  "shape": 2,
  "id": "20261128-164049-195b72", "owner_id": 1, "name": "Hares · Pack Hares", "name_auto": true, "created": 1795880449.05,
  "ad": {
    "photos": ["uploads/product_7ae61ddb.jpeg", "uploads/product_6a47dfaa.jpeg", "uploads/product_a1bd7205.jpeg"],
    "brand": "Hares", "brand_id": 1,
    "info": "Pack Hares: baggy 49 DT, compression 39 / 43 DT",
    "offer": "", "format": "auto", "story": ""
  },
  "cast": {
    "actors": [{"id": "a1", "from_actor": 1, "image": "images/actor_16.jpg", "options": [], "st": "done", "err": ""}],
    "places": [
      {"id": "p1", "from_place": 1, "image": "images/place_13.jpg", "name": "", "description": "plcae in tunis"},
      {"id": "p2", "from_place": 2, "image": "images/place_18.jpg", "name": "", "description": "Tunisian gym"}
    ]
  },
  "settings": {"voice_id": "JBFqnCBsd6RMkjVDRZzb", "quality": "hd", "captions": true, "end_card": true},
  "scenes": [
    {"id": "s1", "kind": "talking", "secs": 4.94, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p2", "spot": ""},
       "speech": {"text": "Asma3 hedhy w 9oli chrayek Hares jebetlek el look el kemel, baggy w compression.", "recording": "audio/line0_rec.webm"}
     },
     "made": {
       "voice": {"file": "audio/line0_voice.mp3", "secs": 4.94, "st": "done", "err": {"code": "text_changed", "params": {"n": 1}}},
       "picture": {"file": "images/scene0_1.jpg", "st": "done"},
       "video": {"file": "", "st": "error"}
     }},
    {"id": "s2", "kind": "talking", "secs": 5.62, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p2", "spot": ""},
       "speech": {"text": "Touche el ebde3 mta3 Hares…", "recording": "audio/line2_rec.webm"}
     },
     "made": {
       "voice": {"file": "audio/line2_voice.mp3", "secs": 5.62, "st": "done"},
       "picture": {"file": "images/scene0_1.jpg", "st": "done"},
       "video": {"file": "", "st": "error"}
     }},
    {"id": "s3", "kind": "broll", "secs": 5.38, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "product": {"photos": [], "detail": "Close-up of the grey and white piping on the side of the baggy, worn by the same person, same place"},
       "speech": {"text": "Siwa fel billet de contour…", "recording": "audio/line3_rec.webm"}
     },
     "made": {
       "voice": {"file": "audio/line3_voice.mp3", "secs": 5.38, "st": "done"},
       "picture": {"file": "images/scene3_0.jpg", "st": "done"},
       "video": {"file": "clips/scene3_1.mp4", "st": "done"}
     }},
    {"id": "s4", "kind": "broll", "secs": 4.36, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "product": {"photos": [], "detail": ""},
       "speech": {"text": "Baggy wa7dou b 49 DT…", "recording": "audio/line1_rec.webm"},
       "text": [{"at": 0, "text": "Baggy 49 DT", "on_word": ""}]
     },
     "made": {
       "voice": {"file": "audio/line1_voice.mp3", "secs": 4.36, "st": "done"},
       "picture": {"file": "images/scene1_0.jpg", "st": "done"},
       "video": {"file": "clips/scene1_0.mp4", "st": "done"}
     }},
    {"id": "s5", "kind": "talking", "secs": 3.76, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "speech": {"text": "El faza hedhy tkasser el look el mo3tad…", "recording": "audio/line4_rec.webm"}
     },
     "made": {
       "voice": {"file": "audio/line4_voice.mp3", "secs": 3.76, "st": "done"},
       "picture": {"file": "images/scene0_1.jpg", "st": "done"},
       "video": {"file": "clips/scene4_3.mp4", "st": "done"}
     }},
    {"id": "s6", "kind": "broll", "secs": 8.36, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "product": {"photos": [], "detail": "Close-up of the compression shirt fabric and sleeve, worn by the same person, same place"},
       "speech": {"text": "W el compression…", "recording": "audio/line5_rec.webm"},
       "text": [{"at": 0, "text": "39 DT · 43 DT", "on_word": ""}]
     },
     "made": {
       "voice": {"file": "audio/line5_voice.mp3", "secs": 8.36, "st": "done"},
       "picture": {"file": "images/scene5_0.jpg", "st": "done"},
       "video": {"file": "clips/scene5_1.mp4", "st": "done"}
     }},
    {"id": "s7", "kind": "talking", "secs": 5.2, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "speech": {"text": "lebsa ta3kes khedmet snin…", "recording": "audio/line6_rec.webm"}
     },
     "made": {
       "voice": {"file": "audio/line6_voice.mp3", "secs": 5.2, "st": "done"},
       "picture": {"file": "images/scene0_1.jpg", "st": "done"},
       "video": {"file": "", "st": "error"}
     }},
    {"id": "s8", "kind": "broll", "secs": 4.44, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "product": {"photos": [], "detail": "The three products from the photos laid out together on a bench, same place, same light"},
       "speech": {"text": "Ema ki tekhouhom el 3…", "recording": "audio/line7_rec.webm"},
       "text": [{"at": 0, "text": "3 = 99 DT", "on_word": ""}]
     },
     "made": {
       "voice": {"file": "audio/line7_voice.mp3", "secs": 4.44, "st": "done"},
       "picture": {"file": "images/scene7_0.jpg", "st": "done"},
       "video": {"file": "clips/scene7_3.mp4", "st": "done"}
     }},
    {"id": "s9", "kind": "talking", "secs": 9.8, "shot": {"framing": "", "camera": ""}, "subtitles": true,
     "layers": {
       "actor": {"actor": "a1", "wearing": ""},
       "place": {"place": "p1", "spot": ""},
       "speech": {"text": "W ki tekhou zouz…", "recording": "audio/line8_rec.webm"},
       "text": [{"at": 0, "text": "2 = 79 DT", "on_word": ""}]
     },
     "made": {
       "voice": {"file": "audio/line8_voice.mp3", "secs": 9.8, "st": "done"},
       "picture": {"file": "images/scene0_1.jpg", "st": "done"},
       "video": {"file": "", "st": "error"}
     }}
  ],
  "transitions": [],
  "final": {"video": "out/ad_3.mp4", "st": "done", "err": ""},
  "take": {"file": "", "new": false, "secs": 0},
  "plan": {"st": "idle", "err": ""},
  "costs": [], "fal_urls": {"…": "…"},
  "pending": {"s1:video": {"fp": "a26926a5a1192eda", "rid": "01a22951-…", "model": "bytedance/omnihuman/v2"}, "…": "s3, s7, s9"}
}
```

What converting it by hand showed:
- **Files keep their old names** (`images/scene0_1.jpg`): only new files get id names. Nothing on disk moves.
- **Old pictures have no fingerprint,** so they count as up to date until something under them changes. Then they
  are out of date like any other.
- **The fingerprint is needed.** In this ad, scenes 1 and 2 are in the gym and scene 5 is in the other place, yet
  scene 5 shows the same picture as scene 1 (made before its place changed). Today nothing marks it.
- **Product layers don't know their photo** in old ads (`photos: []`: the planner wrote "the baggy" in words). The
  prompt builder keeps sending every photo when the list is empty, as today.
- **`shot` and `camera` are empty** in this ad (an older planner): an empty shot means "the AI decides".
- **`pending` must be keyed by id:** the jobs left in it (`scene0_clip`, `scene6_clip`…) would point to the wrong
  scene after a move.

## What we did not choose, and why
- **Rows per scene or per clip in the database:** decision 008 still holds. The save line is 1 ms; fal is 90 s.
- **Keeping lines and scenes as two lists matched by position:** moving one scene would need both lists moved in
  step, and every job and file found by number. Ids fix this once.
- **Storing the prompts in the ad:** they go stale when the layers change and leak our prompt work to the browser
  (#41). The usage log already keeps what was sent, with its cost.
- **Clips that cover several scenes** (`"scenes": ["s1"…"s9"]`): the actor is stored once, but moving, deleting
  or changing one scene means splitting or shortening clips, with rules to test. The seller sees no difference:
  the timeline draws the same long bar either way.
- **Layer definitions in the database,** editable without a deploy: the definitions carry tested prompt sentences,
  so they belong in code with their tests. Sellers' own layers are an idea for later.
- **Converting all ads at once (a migration):** upgrading on read touches nothing until an ad is opened, and an ad
  that fails to upgrade fails alone.

## As built (#48)
Ads are stored in this shape since #48 (`backend/app/services/timeline.py`). A few things differ from the plan
above, or were left for later:

- **Today's screens read a classic view.** `timeline.classic()` turns the timeline back into the old shape
  (`script.lines` and `script.scenes`), each scene with its `id`; `timeline.from_classic()` writes a changed classic
  view back, keeping what only the timeline holds (other labels, sound effects, the story…). `projects.load()` and
  `projects.edit()` go through it, so the screens and most of the code didn't change. They move to the timeline
  itself with the editor (#50, #51).
- **Jobs, files and fal requests use the scene id:** `images/s4_0.jpg`, `clips/s4_1.mp4`, `audio/s4_voice.mp3`,
  `pending["s4:video"]`. A job finds its scene by id when it finishes, so a scene that moved meanwhile still gets
  its own picture. Older files keep their names.
- **`secs` is the scene's own length.** The voice's length is in `made.voice.secs`; a scene with a voice lasts as
  long as its voice. (Both values stay, so nothing is lost either way.)
- **Kept until the screens change:** the actor's typed description (`cast.actors[0].description`, used to make a
  new face), the place being made (`cast.new_place`, its options and status), `settings.ambience` (the place sound
  on or off) and `settings.place_skip`. `made.picture.made_from` stays until the fingerprint replaces it (#49).
- **Also in the record:** `last_id` (so a deleted scene's id is never used again), `plan.written` (a script exists,
  even an empty one) and a scene's `more` (what the classic code adds to a scene, e.g. where the face is).
- **Splitting a scene** gives both halves the same voice and video files, the second one with `from` (where it
  starts in the file) and its own `secs`.
- **Prompts from the layers (#49):** `services/prompts.py` gathers one scene's layers, a cheap text AI
  (`PROMPT_LLM_MODEL`) writes the English of each free-text slot, and code adds our rules for each model (picture,
  lip-sync acting, product-shot motion). The prompt and the references used go to the usage log (`detail`), never
  into the ad. The planner writes its choices, the sheet and the ad's story in the seller's language; the light
  is picked from the place. Each picture and video saves a fingerprint (`made.*.hash`); `view()` marks a scene
  whose layers no longer match, with the credits to redo it. `usage_id` isn't saved yet: the usage row is found
  by the provider's request id.
- **A production crew writes the prompts (#90):** `services/crew.py` replaces the text AI above. Each role decides
  one thing and a later role can't change it: the director plans the whole ad as one shot list (it has seen the
  product's photos), the cameraman turns each shot into the prompts, the checker sends them back once. The shot list
  is kept with the ad (`prompts.json`); a scene that changes is directed again alone, the others are locked.

## What it means
- **#48** writes the upgrade (`shape` 1 → 2) as a pure function with tests on real ads, keeps the old `script` as
  `v1`, and makes the jobs and files use scene ids. The old screens keep working from a view built from the
  timeline until the editor replaces them.
- **#49** writes the final prompt from a scene's layers at generation time, and saves the fingerprint and the
  `usage_id` with each part.
- **#50, #51** show and edit this shape: #50 draws neighbours with the same value as one clip, #51 tests the
  move, delete and split rules above.
- **The usage log** needs a place for the full prompt and the reference pictures of each call (#49).
- **Watch for:** a record that grows large (many redone pictures keep `options`; old options can be trimmed), and
  upgrade bugs (compare the old and the upgraded ad on every local ad before switching).
