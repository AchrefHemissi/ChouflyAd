# Example: the Hares Baggy ad, step by step

A real run of the pipeline, kept as it happened: every prompt the AI roles wrote, what each step cost, and what went
wrong. It makes a 19-second 1080×1920 ad for **Hares**, a Tunisian gym-wear brand, from two product photos and the
seller's own Derja recordings. Total provider cost: **$4.40**.

<video src="assets/example/hares-baggy-ad.mp4" controls width="320"></video>

[Watch the ad](assets/example/hares-baggy-ad.mp4) (720p copy) · [all the prompts, raw](assets/example/prompts.json)

![Frames of the finished ad](assets/example/contact-sheet.jpg)

## 1. What went in

| Input | |
|---|---|
| Product photos | ![baggy](assets/example/product-baggy.jpg) ![compression top](assets/example/product-compression.jpg) |
| Brief | "Hares baggy track pants (black, grey curved piping on each leg) 49 DT and compression top, for men who train at the gym" |
| Words | 4 lines in Tunisian Derja, the seller's own voice recordings (4-6 s each) |
| Settings | HD (1080p), kind of ad "review", spoken language Derja |
| Scenes | talking, product shot, talking, product shot |

The seller writes **no prompt**. The scene "scenario" fields were one plain sentence each, for example *"The baggy track
pants: we discover the curved grey line that runs down each leg."*

## 2. What the system did

Times are from the server log of the run (about 20 minutes, most of it waiting for the video models).

| Step | Role / model | What it produced | Cost |
|---|---|---|---:|
| Product look | Sonnet 5.5 | reads the photos once: what it is, how it is worn, 3 strengths a camera can show | $0.014 |
| Actor | Nano Banana 3, 3 candidates | three faces to pick from | $0.196 |
| Place | Nano Banana 3, 3 candidates | three rooftops to pick from | $0.217 |
| Director | Sonnet 5.5 | the whole ad shot by shot: one character, beats, framing, camera | $0.035 |
| Cameraman, Checker | Haiku 5.5 | a picture and a video prompt per scene, checked once | $0.01 in all |
| Scene pictures (3) | Nano Banana 3 | the first frame of scenes 1, 2 and 4 (scene 3 reuses scene 1's) | $0.217 |
| Names and detail finder | Haiku 5.5 / Sonnet 5.5 | names the actor and place; finds where a product detail sits in the picture | $0.044 |
| Inspector (3 pictures) | Sonnet 5.5 | compares each picture with the real photos before video is paid | $0.075 |
| Talking clips (2) | OmniHuman 1.5, then Sync 3 | the acting, then the lips redrawn on the voice | $2.55 |
| Product shots (2) | Kling 2.5 Turbo | a 5 s and a 10 s clip | $1.05 |
| Final video | ffmpeg | clips + voice + price captions | free |
| | | **Total** | **$4.40** |

($4.23 on fal, $0.17 for all the text and vision AI roles.)

## 3. The product, read once

The Product look role looked at the two photos and wrote this, which every later role reuses:

> **what:** black tracksuit set: wide-leg track trousers and fitted long-sleeve top
> **worn on:** whole body
> **details:** Matte black set. Trousers have a gathered elastic waistband, slanted side pockets at the hips, very wide straight legs with slightly gathered hems, and a thin light grey piping curving down each lower leg. The top is a close-fitting crew-neck long-sleeve shirt with raglan sleeves and tonal seams down both sides.

It also listed three **strengths**, each with where it starts and ends, so a camera could follow it:

| Strength | Begins | Ends |
|---|---|---|
| the thin light grey piping that curves down each leg | outer side of the leg, just below the knee | the hem, above the shoe, curving to the front of the ankle |
| the very wide straight trouser legs falling from the hips to the hem | the hips, below the elastic waistband | the gathered hem at the ankle |
| the fitted raglan-sleeve top with tonal seams down the sides | the neckline, where the raglan seam starts at the collar | the bottom hem at the waist |

## 4. A better actor

The first versions made faces that looked rendered. This run asked for real skin instead:

> A Tunisian man of about 25 with an athletic gym build. Short skin-fade haircut, a neat short beard, olive skin. Real
> unretouched skin: visible pores, tiny blemishes, uneven tone, fine facial hair, slight shine on the forehead. A calm,
> confident, direct look; relaxed jaw; natural asymmetry. A real guy from the neighbourhood who trains, not a model, no
> beauty filter, no studio gloss. Shot like a phone photo.

![The three actor candidates](assets/example/actors.jpg)

The middle one was picked (the most natural skin, a slightly off-axis face). The place was described the same way, "real
and a bit rough, not a studio":

![The three place candidates](assets/example/places.jpg)

## 5. The Director

The Director sees the whole ad at once. It first **cast one character** that every shot then plays:

> A grounded gym regular who stands planted and square, chest open, shoulders back. Few gestures, short and firm. Calm, sure small smile, deep steady look straight into the lens, speaking like a friend giving an honest tip, never selling hard.

Then it planned each shot. Shot 1, for the line *"Listen up, and let me tell you, Hares brought you the complete look: baggy and compression."*:

| On | Hands | Face |
|---|---|---|
| “Listen up” | both still at the sides | small sure smile, eyebrows lifted slightly in greeting |
| “Hares brought you the complete look” | right hand rises from the hip with an open hand offering toward the outfit, then drops back to the side | calm, steady look, smile slightly wider |
| “baggy and compression” | both at the sides | firm, confident, a slow single nod |

Start of the shot: eyes straight into the camera, hands relaxed at the side of the thigh, body standing square to the camera in the middle of the rooftop terrace, feet planted, shoulders back.
Framing **knees**, camera **static**, light *soft daylight, white walls*.

All four shots:

| Scene | Purpose | Feeling | Framing | Move | How it links |
|---|---|---|---|---|---|
| 1 · talking | hook and present the look | calm confidence | knees | none | Opens the ad on the whole outfit; the next shot moves in on the pants. |
| 2 · product shot | show the grey curved line | admiring | product | follow | Continues from the opening look, closing on the hem; the next shot returns to his face to talk. |
| 3 · talking | claim: breaks the usual look | sure, convinced | knees | none | Comes back to the opening picture after the pants close-up; the next shot shows the full outfit for the offer. |
| 4 · product shot | give the offer: 3 pieces for 99 DT | generous, upbeat | product | reveal | Follows his last words with the whole outfit as the closing picture of the offer. |

Note what the Director decided on its own:

- **Few gestures.** One open hand on the long line, none on the others, because every extra gesture is a chance for the
  video model to deform the product.
- **Product shots show one strength each**, never a plain zoom: scene 2 *follows* the grey piping from below the knee to
  the hem; scene 4 *reveals* the top (close on the neckline, then back to the whole outfit).
- **Faces stay out of the product shots**; the actor never turns around or moves in them.

## 6. The Cameraman and the Checker

The Cameraman turns one shot into the two prompts the models need. The Checker reads them against the shot and the
seller's forms, and may send them back **once**. In this run the Checker found nothing to correct.

**Scene 1, picture prompt** (for Nano Banana 3, with the actor, the place and both product photos as references):

> A Tunisian man of about 25 with an athletic gym build, a short skin-fade haircut, a neat short beard and olive skin with visible pores, tiny blemishes, uneven tone, fine facial hair and slight shine on the forehead stands square to the camera in the middle of a concrete rooftop terrace used as a gym in Tunis. Behind him the nearest white wall and the grey concrete floor are out of focus, with a bench and a few dumbbells at the edge. His eyes look straight into the camera, his right and left hands relax at the sides of his thighs, his shoulders are back and his chest is open, and a small sure smile starts with a friendly nod of greeting. He wears the black Hares compression long-sleeve top and the black Hares baggy track pants with the thin grey curved line down each leg, the full outfit shown from the knees up with his face in frame. The camera is static at chest height, held vertically, in soft daylight from the white walls. Candid, photorealistic vertical phone photo.

**Scene 1, video prompt** (for OmniHuman, 944 characters, the limit is 1000):

> He stands planted and square, chest open, shoulders back, a grounded gym regular with calm confidence. He speaks like a friend giving an honest tip, saying, "Listen up, and let me tell you, Hares brought you the complete look: baggy and compression." His voice is calm and direct, never selling hard. On "Listen up": his eyes stay on the camera, both hands are still at his sides, his chest stays open, and a small sure smile lifts his eyebrows slightly in greeting. On "Hares brought you the complete look": his eyes stay on the camera, his right hand rises from the hip with an open palm offering toward his outfit, then drops back to his side, his face calm and steady, his smile slightly wider. On "baggy and compression": his eyes stay on the camera, both hands are at his sides, his body is still, and his look is firm and confident with a slow single nod. The camera stays still. He holds the last pose, a firm steady look into the lens.

Two details matter here. The spoken words always go **by their English meaning**, since the models read English only
and the voice comes from the seller's own recording. And every gesture is tied to **the words it happens on**.

<details><summary>Scene 3 (talking), video prompt</summary>

> He says, in meaning, "This piece breaks the usual gym look: you feel you are wearing the best trousers." He feels sure and convinced. He stands like a grounded gym regular, planted and square, chest open, shoulders back, speaking like a friend giving an honest tip, never selling hard. On "This piece breaks the usual gym look": his eyes stay on the camera, both hands stay still at his sides, his body stays planted with chest open, and his face is calm with a slight lift of the chin, firm. On "you feel you are wearing the best trousers": his eyes stay on the camera with chin up, his right hand opens beside the hip toward the pants in a quick short move, then drops back at once, his hips and shoulders still face the camera, and his face gives a small satisfied smile with one slow nod. He ends still on that last pose, held, looking into the lens.

</details>

<details><summary>Scene 2 (product shot, the grey piping), picture and video prompts</summary>

**Picture**

> A Tunisian man of about 25 with an athletic gym build, short skin-fade haircut and a neat short beard, olive skin with visible pores, tiny blemishes and slight shine on the forehead, stands on a concrete rooftop terrace used as a gym in Tunis, with white walls behind him, a concrete floor under his feet, and a bench and a few dumbbells nearby. He wears the black Hares compression long-sleeve top and the black Hares baggy track pants with the grey curved line. His face is out of the frame, his hands are relaxed at his sides, and his body stands planted and still. The Hares baggy track pants are shown from just above the waistband down to the shoes, with the thin light grey piping curving down each leg on the matte black fabric and the wide legs falling to the shoes. The camera is held steady at waist height, framing the whole pants from the waistband to the shoes with the face out of the frame. Soft daylight falls on the white walls. The look is a candid, photorealistic vertical phone photo.

**Video**

> The man stands still, planted and square, hands relaxed at his sides, his face out of frame. The camera hovers close to his black track pants and glides slowly down along the thin light grey piping, starting on the outer side of the leg just below the knee and moving down to the hem above the shoe, where it curves to the front of the ankle. The matte black fabric and the wide legs stay still as the camera moves. Everything else stays still.

</details>

<details><summary>Scene 4 (product shot, the whole outfit), picture and video prompts</summary>

**Picture**

> A Tunisian man of about 25 with an athletic gym build, short skin-fade haircut, neat short beard and olive skin, stands planted and square on a concrete rooftop terrace used as a gym in Tunis, with white walls behind him and a grey concrete floor underfoot. His face is out of the frame, cut at the neck, and his hands hang relaxed at his sides. He wears the matte black Hares compression long-sleeve top with raglan sleeves and tonal seams, and black Hares baggy track pants with thin light grey piping curving down each leg, the very wide straight legs falling to the shoes. The frame shows the whole outfit, from the collar at the top edge to the shoes at the bottom edge, nothing cut off. It is a vertical phone photo taken at chest height, camera static and straight-on. Soft daylight falls on the white walls and the black fabric. Candid, photorealistic, real unretouched skin texture, no studio gloss.

**Video**

> Very close on the fitted black top, the camera hovering at the neckline where the raglan seam starts at the collar, with the tonal seams running down the sides. The man stands still, planted and square, his hands relaxed at his sides. The camera slowly pulls back and down, the top passing to the waist, then the wide black pants with the grey piping, until the whole outfit is in frame from collar to shoes. The man does not move. Everything else stays still.

</details>

## 7. The first picture, checked before it is animated

![Scene 1's picture](assets/example/scene1-picture.jpg)

The Inspector compared it with the two real product photos, part by part (seams, piping, width of the legs). It reported
**no serious difference**, so the money for the video was spent. Had it found one, it would have sent a fix to the next
picture and warned the seller in their language.

Scene 3 reuses this picture for free (the Director gave it the same first instant), so the actor is the same person.

## 8. The talking clips: two models

For each talking scene the picture and the seller's voice go to **OmniHuman 1.5** (acting), and its result and the same
voice go to **Sync 3**, which redraws only the mouth. About $0.16/s plus $0.13/s. The product shots are made by
**Kling 2.5 Turbo** from the picture, with the "follow" and "reveal" moves above. The final video is put together with
ffmpeg.

## 9. What was not good

Written down on purpose:

- **The light is flat.** The prompt asked for warm late-afternoon sun; the pictures came out overcast. The look is real
  but not cinematic.
- **The talking scenes are almost the same pose.** That follows the "few gestures" rule, but it can look stiff. One
  gesture the model made (a hand on the chest) was not the one planned (an open palm toward the outfit).
- **A product shot was paid for longer than it is used.** Scene 2 was filmed as 10 s ($0.70) and used for about 5-6 s.
  A 5 s clip would have saved $0.35.
- **Captions are plain white boxes.**
- **The voice was not converted in this run.** The ElevenLabs key was rejected, so the seller's previously converted
  voice files were reused. The speech-to-speech step was therefore not exercised.
- Lip-sync quality was judged by eye on the video, not measured.

## 10. Reproduce it

```
python -m app.cli give-pack --email you@example.com --pack agence    # credits for a throwaway account
```

Run the backend in real mode with your keys (`MOCK_MODE=0`), create an ad, upload the photos and recordings, then use
the editor: actor, place, pictures, clips, export. About $4-5 and 20 minutes. Everything above is also kept in the ad's
`prompts.json`, and every call with its cost on `/admin`.
