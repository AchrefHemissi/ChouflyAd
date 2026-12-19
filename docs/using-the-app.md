# Using the app

Writing a script, and tips for good results.

[← Back to the README](../README.md)

## Using the app

### Writing your own script

Click **J'écris moi-même**. You get 3 starter lines (hook → product → price + call to action) and matching scenes.
- Type each voice line in Derja, the way you will say it. Keep French words in Latin letters ("اعمل commande توّا").
- **+ Ajouter une phrase** adds a line with its own talking scene. Under **Scènes et acteur**, change a scene to
  **Plan produit** to show the product while your voice plays.
- Image prompts are in English and describe each scene ("The same man wearing the baggy pants, Sidi Bou Said,
  sunset"). Leave the defaults if you are not sure.
- Click **Enregistrer et continuer** to go to the Voice step.

### Tips for good results

- **Voice:** quiet room (a closet full of clothes is perfect), phone/mic ~20 cm away, read like a real ad with energy.
  The actor's face and body follow the energy of your voice: a flat reading gives a flat actor.
- **Paste your whole text** in the Script step and press *Let's plan the scenes* (2 credits). The AI
  understands the Derja and cuts it into **scenes**: consecutive talking sentences stay in one lip-sync clip (up to
  ~12 s), product details become product shots with the voice over them (no lip-sync, cheaper). Your words never
  change. Then shape the flow on the scene cards: edit the words, switch a scene between *To the camera* and
  *Product shot*, move, split, merge, add or delete scenes, set the on-screen text.
  How each scene is directed (English meaning, tone, gesture, pose, framing) is not shown to customers;
  admins see it under *Direction (admin)* on each card.
- **My actors, My places, My brands** (left menu): make actors (3 faces to choose from, or a real person's photo
  with their consent), filming places (3 to choose from) and brands (name, description, logo) once, outside any ad.
  In an ad, each is one click and free: the Actor step lists your actors and places, the Product step your brands.
- **Brands:** on the Product step, save a brand once (name, what it sells and its tone, logo) and pick it in any ad.
  The scenario reads its description; the end card shows its logo.
- **Choices made once per ad:** the actor's face (3 to choose from) and the place (3 to choose from, Actor step).
  Every scene picture is made from them, so each scene gets one picture.
- **What makes the scenes look like one shoot** (the workflow Higgsfield recommends, built in):
  - one **character and place sheet** (exact clothes, one place, one light) is pasted into every image and video prompt;
  - each scene gets a **camera move** and an exact spot from the scenario;
  - pick a **kind of ad** (Try-on, Review, Unboxing, Offer) before planning: the scenario follows that structure;
  - each scene gets **3 starting pictures** (`SCENE_IMAGE_OPTIONS`): pick the best one before paying for its video;
  - a product shot right after a talking scene is made **from the last frame of that video** (`CHAIN_PRODUCT_SHOTS`),
    so its picture comes by itself once that video is ready;
  - a soft **sound of the place** (street, shop, café…) plays under the voice (switch on the Video step).
- **Choose the voice by ear:** the Voice step lists every voice with its free ElevenLabs sample (▶). Listening costs
  nothing. Recording is free too: a take is converted (and paid) only when you press *Keep and convert*.
- **Record block by block.** Same place, same phone distance, same energy: press *Hear the end of the block before*
  to continue in the same tone, and move your hands while you speak. When the video is put together every block is
  brought to the same loudness, with a tiny fade and a short breath between blocks, so it sounds like one recording.
  Confident readers can still record everything in one take (cut at the pauses).
  Aim for 25–35 s in total: longer ads cost more credits and lose viewers.
- **Product photos:** clear, front view, plain background. The image model copies them, so check every scene image
  against the real product (cut, seams, piping) before making its clip.
- **Actor:** regenerate until you like the face *before* making scenes. Changing the actor later means redoing the scenes.
- **On-screen text** works best in Latin letters / numbers ("131 DT → 99 DT", "Commandi tawa").
  For full Derja captions, add them in CapCut after downloading.
- **Music:** only use music you have the right to use in ads. Music runs under the whole ad, which is a big part
  of what makes the scenes feel like one video. Put a track you have the rights to at
  `backend/assets/music/default.mp3` (or set `DEFAULT_MUSIC` in `.env`): every ad without its own music uses it.
- **Actor library:** a face is made (and paid) once, then reused for free in any ad. The first actor made from the
  default description becomes the shared default actor for every account; actors someone describes are kept in
  their own library (private). Pick one in the Actor step, or describe a new one.
- **One place for the whole ad:** the first talking scene sets the place, the light and the clothes. *Make all
  images* makes it first, then every other scene from it. The other talking scenes reuse its picture (free), so
  the actor is the same at every cut; give a talking scene its own "What we see" to change that.
- **The edit:** clean cuts (no fades, `SCENE_FADE`), talking scenes alternate wide and close-up with a slow
  push-in, product shots up to 7 s use a 5-second clip played a little slower. Derja subtitles from your text,
  prices placed where they never cover the face (the app finds the face in each scene), and an end card (brand,
  last price, *Commandi tawa*). Subtitles and end card can be switched off in the Video step; changing them is free
  (make the video again).
- **Before posting:** have a Tunisian listen, and tick the *AI-generated* label on Meta/TikTok.
