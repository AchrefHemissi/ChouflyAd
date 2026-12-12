# 009: Store the ad as a timeline (scenes, clips, and what was made)

- **Date:** 2026-12-12
- **Status:** Proposed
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
becomes a timeline: **scenes** with ids, **clips** on tracks, and what was **made** for each scene.

### The shape
```json
{
  "shape": 2,
  "id": "…", "owner_id": 1, "name": "…", "name_auto": true, "created": 1795880449.05,

  "ad": {
    "photos": ["uploads/product_1.jpeg"],
    "brand": "Hares", "brand_id": 1,
    "info": {"text": "Pack Hares: baggy 49 DT…", "en": "…"},
    "offer": {"text": "", "en": ""},
    "format": "try_on",
    "story": {"text": "", "en": ""}
  },
  "cast": {
    "actors": [{"id": "a1", "from_actor": 1, "image": "images/actor_16.jpg", "options": [], "st": "done", "err": ""}],
    "places": [{"id": "p1", "from_place": 1, "image": "images/place_13.jpg", "name": "", "description": "…"}]
  },
  "settings": {"voice_id": "…", "quality": "standard", "captions": true, "end_card": true},

  "scenes": [
    {"id": "s1", "kind": "talking", "secs": 4.94, "shot": {"framing": "medium", "camera": "static"}, "subtitles": true}
  ],
  "clips": [
    {"id": "c1", "track": "actor",   "scenes": ["s1", "s2"], "actor": "a1", "wearing": {"text": "", "en": ""}},
    {"id": "c2", "track": "place",   "scenes": ["s1", "s2"], "place": "p1", "spot": {"text": "", "en": ""}, "light": ""},
    {"id": "c3", "track": "product", "scenes": ["s3"], "photos": [0], "detail": {"text": "", "en": "the side piping"}},
    {"id": "c4", "track": "action",  "scenes": ["s3"], "chips": ["shows_fabric"], "text": {"text": "", "en": ""},
                                     "mood": "proud", "pose": {"text": "", "en": ""}},
    {"id": "c5", "track": "speech",  "scene": "s1", "text": "Asma3 hedhy…", "recording": ""},
    {"id": "c6", "track": "text",    "scene": "s4", "at": 0, "text": "Baggy 49 DT", "on_word": ""},
    {"id": "c7", "track": "sound",   "from": "s1", "to": "s9", "ambience": "gym"},
    {"id": "c8", "track": "music",   "from": "s1", "to": "s9", "file": ""}
  ],
  "transitions": [],

  "made": {
    "s1": {
      "voice":   {"file": "audio/s1_voice.mp3", "secs": 4.94, "st": "done", "err": "", "hash": "…"},
      "picture": {"file": "images/s1_0.jpg", "options": [], "st": "done", "err": "", "hash": "…", "usage_id": 812},
      "video":   {"file": "clips/s1_0.mp4", "st": "done", "err": "", "hash": "…", "usage_id": 815}
    }
  },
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

**Clips: two kinds of track** (as in the vision)
- **"Make the picture" tracks** (`actor`, `place`, `product`, `action`, later `props`) hold a list of `scenes`.
  They snap to cuts: a clip covers whole scenes, and only scenes next to each other.
- **"Added at the end" tracks** belong to one `scene` plus an offset `at` in seconds (`speech`, `text`,
  `sfx`), or run `from` one scene `to` another (`sound`, `music`). They move with their scene.
- **One clip per track per scene** for "make the picture" tracks. Two Product clips on one scene come later.
- **No clip means "the AI decides"** (or "nothing", for tracks like music). That is what "simple by default"
  means in the data.

**Free text has two versions:** `{"text": "seller's words", "en": "English"}`. `en` is written once when `text`
changes (a cheap model, #49), and only `en` reaches the models. Chips are stored as codes (`shows_fabric`), never
as words, so the seller's language doesn't matter.

**The Ad card** is `ad`: the photos, the brand, the product info, the price or offer, the format and the story.
Everything that is about the whole ad and not one scene.

**The ad's own actors and places** are in `cast`. Each has an id that clips point to. One made in the ad keeps its
`options`, `st` and `err` while it is being made, as today's `actor`. One from the library keeps its
`from_actor` / `from_place`.

**What was made** is in `made`, by scene id: `voice`, `picture`, `video`. Each keeps its file, its status, and:
- **`hash`:** a short fingerprint of the clips and settings that went into it. When the scene's layers no longer
  give the same fingerprint, the part is "out of date". It replaces `made_from` and catches every change, not just
  the actor and the place.
- **`usage_id`:** the row in the usage log that holds the full prompt, the reference pictures, the model and the
  cost. The prompt itself is **never** stored in the ad: it is built from the clips each time (#49).

**Transitions (later, #52):** `transitions` stays an empty list for now. A transition will be
`{"between": ["s2", "s3"], "kind": "continues", "carries": {"text": "", "en": ""}}`. Until then, today's built-in
links keep working: the shared take of talking scenes (`shares_anchor`) and the product shot that continues from
the scene before (`follows_talking`).

**Layer definitions are in code,** not in the ad: which track kind, what a clip holds, its card, and its English
sentence for each model. An ad only holds the clips. Undo is kept in the browser.

**`shape` is the shape's number.** Today's ads have none and count as shape 1. The table's `version` column and
the `_version` key are the row's save counter (for safe saves), a different thing: hence the name.

### When scenes change
| What the seller does | What happens to the clips | What happens to `made` |
|---|---|---|
| **Moves a scene** | its "added at the end" clips move with it. A "make the picture" clip whose scenes are no longer next to each other splits into one clip per run (same content, new ids). | Nothing: a scene relies only on its own layers. Exception until #52: a product shot that continues from the scene before is out of date when that scene changes, because its fingerprint includes that scene's last frame. |
| **Deletes a scene** | its id is taken out of every clip's `scenes`. A clip left with none is deleted, a clip split by the hole is split. Its own speech, text and sfx clips go. A `from`/`to` on it moves to the nearest scene left. | Its `made` entry goes. Its files stay until the ad is deleted (undo can bring them back). |
| **Splits a scene at a moment** | a new scene id after it. "Make the picture" clips cover both. The speech is cut at the word nearest the moment, into two speech clips. Text and sfx go to the half they fall in, with `at` shifted. | Both halves keep the picture. The voice and the video are cut at the moment: free, no redo. |
| **Adds a scene** | a new id, no clips: the AI decides, or the seller adds layers. | Nothing yet. |
| **Changes a clip** | — | Only the scenes under it get a new fingerprint, so only they are out of date, with the price to redo. |

### What the browser gets (#41)
The same record, minus: `fal_urls`, `pending`, `_version` (as today), every `hash` and `usage_id`, and every `en`
(the browser shows the seller's words and the chips). `costs` only for admins, as today. There are no prompts
left to hide: they are never stored.

### From today's fields to the new shape
Old ads are upgraded when they are read (#48). The upgrade is a pure function, tested on real ads, and the old
`script` is kept as `v1` in the record until the editor ships, so nothing is lost if the upgrade has a bug.

**The ad**

| Today | New | Note |
|---|---|---|
| `id`, `owner_id`, `name`, `name_auto`, `created` | same | |
| `photos`, `brand`, `brand_id` | `ad.photos`, `ad.brand`, `ad.brand_id` | |
| `info` | `ad.info.text` | `en` written on the first change |
| `format` | `ad.format` | `auto` stays allowed |
| — | `ad.offer`, `ad.story` | new; empty in old ads |
| `voice_id`, `quality`, `captions`, `end_card` | `settings.*` | |
| `place_skip` | dropped | a scene with no Place clip already means "the AI picks" |
| `actor` | `cast.actors[0]` (id `a1`) | `made` kept while unused; `from_actor`, `options`, `st`, `err` kept |
| `places[k]` | `cast.places[k]` (ids `p1`, `p2`…) | |
| `place` (the single place, older ads) | `cast.places[0]` when `places` is empty | then dropped |
| `script.actor_prompt` | dropped | the actor's description comes from the library (#49) |
| `script.sheet.wardrobe` | `wearing.en` on the Actor clip(s) | |
| `script.sheet.place`, `.light` | `spot.en`, `light` on the Place clip(s) | |
| `script.sheet.ambience`, `ambience` | a Sound clip on every scene | none when empty |
| `music` | a Music clip on every scene | none when empty |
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
| `line.text`, `line.recording` | a Speech clip on the scene | `rec_secs` goes into `made.voice` |
| `line.converted`, `line.st`, `line.err` | `made[s].voice` | |
| `scene.cast` | the Actor clip's `actor` (a new `cast.actors` entry when it isn't there yet) | none: the ad's actor |
| `scene.place` | the Place clip's `place` | `None` means the first place, as today |
| `scene.setting` | `spot.en` on the Place clip | |
| `scene.image_prompt` in a talking scene | `pose.en` on the Action clip | today it holds the planner's pose |
| `scene.image_prompt` in a product shot | `detail.en` on the Product clip | today it holds the planner's detail |
| `scene.motion_prompt` | `text.en` on the Action clip | |
| `scene.emotion` | `mood` on the Action clip | |
| `scene.meaning` | `intent` on the Action clip | the planner's note on the moment; used by the acting prompt; hidden from the browser |
| `scene.overlay`, `scene.cue` | a Text clip on the scene: `text`, `on_word` | none when empty |
| `scene.image`, `scene.options`, `scene.st_image` | `made[s].picture` | |
| `scene.clip`, `scene.st_clip` | `made[s].video` | |
| `scene.err` | the `err` of the part it is about | |
| `scene.made_from` | dropped | the fingerprint replaces it |
| `scene.line` | dropped | the Speech clip is on its scene |

Next to each other, clips with the same content on the same track are joined into one clip, so an old ad opens
with a few long clips, not one clip per scene.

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
    "info": {"text": "Pack Hares: baggy 49 DT, compression 39 / 43 DT", "en": ""},
    "offer": {"text": "", "en": ""}, "format": "auto", "story": {"text": "", "en": ""}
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
    {"id": "s1", "kind": "talking", "secs": 4.94, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s2", "kind": "talking", "secs": 5.62, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s3", "kind": "broll",   "secs": 5.38, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s4", "kind": "broll",   "secs": 4.36, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s5", "kind": "talking", "secs": 3.76, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s6", "kind": "broll",   "secs": 8.36, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s7", "kind": "talking", "secs": 5.20, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s8", "kind": "broll",   "secs": 4.44, "shot": {"framing": "", "camera": ""}, "subtitles": true},
    {"id": "s9", "kind": "talking", "secs": 9.80, "shot": {"framing": "", "camera": ""}, "subtitles": true}
  ],
  "clips": [
    {"id": "c1",  "track": "actor",   "scenes": ["s1","s2","s3","s4","s5","s6","s7","s8","s9"], "actor": "a1", "wearing": {"text": "", "en": ""}},
    {"id": "c2",  "track": "place",   "scenes": ["s1","s2"], "place": "p2", "spot": {"text": "", "en": ""}, "light": ""},
    {"id": "c3",  "track": "place",   "scenes": ["s3","s4","s5","s6","s7","s8","s9"], "place": "p1", "spot": {"text": "", "en": ""}, "light": ""},
    {"id": "c4",  "track": "product", "scenes": ["s3"], "photos": [], "detail": {"text": "", "en": "Close-up of the grey and white piping on the side of the baggy, worn by the same person, same place"}},
    {"id": "c5",  "track": "product", "scenes": ["s4"], "photos": [], "detail": {"text": "", "en": ""}},
    {"id": "c6",  "track": "product", "scenes": ["s6"], "photos": [], "detail": {"text": "", "en": "Close-up of the compression shirt fabric and sleeve, worn by the same person, same place"}},
    {"id": "c7",  "track": "product", "scenes": ["s8"], "photos": [], "detail": {"text": "", "en": "The three products from the photos laid out together on a bench, same place, same light"}},
    {"id": "c8",  "track": "speech",  "scene": "s1", "text": "Asma3 hedhy w 9oli chrayek Hares jebetlek el look el kemel, baggy w compression.", "recording": "audio/line0_rec.webm"},
    {"id": "c9",  "track": "speech",  "scene": "s2", "text": "Touche el ebde3 mta3 Hares…", "recording": ""},
    {"id": "c10", "track": "speech",  "scene": "s3", "text": "Siwa fel billet de contour…", "recording": ""},
    {"id": "c11", "track": "speech",  "scene": "s4", "text": "Baggy wa7dou b 49 DT…", "recording": ""},
    {"id": "c12", "track": "speech",  "scene": "s5", "text": "El faza hedhy tkasser el look el mo3tad…", "recording": ""},
    {"id": "c13", "track": "speech",  "scene": "s6", "text": "W el compression…", "recording": ""},
    {"id": "c14", "track": "speech",  "scene": "s7", "text": "lebsa ta3kes khedmet snin…", "recording": ""},
    {"id": "c15", "track": "speech",  "scene": "s8", "text": "Ema ki tekhouhom el 3…", "recording": ""},
    {"id": "c16", "track": "speech",  "scene": "s9", "text": "W ki tekhou zouz…", "recording": ""},
    {"id": "c17", "track": "text",    "scene": "s4", "at": 0, "text": "Baggy 49 DT", "on_word": ""},
    {"id": "c18", "track": "text",    "scene": "s6", "at": 0, "text": "39 DT · 43 DT", "on_word": ""},
    {"id": "c19", "track": "text",    "scene": "s8", "at": 0, "text": "3 = 99 DT", "on_word": ""},
    {"id": "c20", "track": "text",    "scene": "s9", "at": 0, "text": "2 = 79 DT", "on_word": ""}
  ],
  "transitions": [],
  "made": {
    "s1": {"voice": {"file": "audio/line0_voice.mp3", "secs": 4.94, "st": "done", "err": {"code": "text_changed", "params": {"n": 1}}},
           "picture": {"file": "images/scene0_1.jpg", "options": [], "st": "done", "err": ""},
           "video": {"file": "", "st": "idle", "err": ""}},
    "s3": {"voice": {"…": "…"}, "picture": {"file": "images/scene3_0.jpg", "st": "done"}, "video": {"file": "clips/scene3_1.mp4", "st": "done"}},
    "s5": {"voice": {"…": "…"}, "picture": {"file": "images/scene0_1.jpg", "st": "done"}, "video": {"file": "clips/scene4_3.mp4", "st": "done"}},
    "…": "s2, s4, s6, s7, s8, s9 the same way"
  },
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
- **Product clips don't know their photo** in old ads (`photos: []`: the planner wrote "the baggy" in words). The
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
- **One clip per scene on every track:** simpler to code, but an actor across 9 scenes would be 9 clips to change.
  Clips that cover several scenes match what the seller sees on the timeline.
- **Layer definitions in the database,** editable without a deploy: the definitions carry tested prompt sentences,
  so they belong in code with their tests. Sellers' own layers are an idea for later.
- **Converting all ads at once (a migration):** upgrading on read touches nothing until an ad is opened, and an ad
  that fails to upgrade fails alone.

## What it means
- **#48** writes the upgrade (`shape` 1 → 2) as a pure function with tests on real ads, keeps the old `script` as
  `v1`, and makes the jobs and files use scene ids. The old screens keep working from a view built from the
  timeline until the editor replaces them.
- **#49** builds the prompts from the clips, writes the `en` versions, and saves the fingerprint and the
  `usage_id` with each part.
- **#50, #51** show and edit this shape. The move, delete and split rules above are what #51 tests.
- **The usage log** needs a place for the full prompt and the reference pictures of each call (#49).
- **Watch for:** a record that grows large (many redone pictures keep `options`; old options can be trimmed), and
  upgrade bugs (compare the old and the upgraded ad on every local ad before switching).
