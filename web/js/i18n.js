// Interface texts in French, English and Arabic. The ad script itself is always written in Derja.
const I18N = {
  fr: {
    cur: "TND", working: "En cours", done: "Prêt", failed: "Échec", delete: "Supprimer", cancel: "Annuler", remove: "Retirer",
    my_ads: "Mes pubs", ad_name: "Nom de la pub", name_saved: "Nom enregistré", saved: "Enregistré",
    mode_test: "Mode test · gratuit", mode_real: "Mode réel · utilise vos crédits",
    home_title: "Votre pub vidéo, en derja tunisienne",
    home_sub: "Les photos de votre produit et votre voix. L'IA crée l'acteur, les scènes et la vidéo.",
    new_ad: "Nouvelle pub", new_ad_name: "Nouvelle pub", your_ads: "Vos pubs",
    no_ads: "Aucune pub pour l'instant. Cliquez sur « Nouvelle pub » pour commencer.",
    no_preview: "Pas encore d'aperçu", ad_ready: "Vidéo prête", next_step: "Prochaine étape :",
    delete_ad: "Supprimer la pub", delete_ad_q: "Supprimer « {name} » ?",
    delete_ad_text: "Les photos, enregistrements, images, clips et vidéos de cette pub seront supprimés de votre ordinateur. Impossible d'annuler.",
    ad_deleted: "Pub supprimée",
    steps: "Étapes", step_of: "Étape {n} sur 6",
    step_product: "Produit", step_script: "Texte", step_voice: "Voix", step_actor: "Acteur", step_scenes: "Scènes", step_video: "Vidéo",
    title_product: "Votre produit", intro_product: "Des photos nettes, de face, sur fond simple. L'IA les recopie dans chaque scène.",
    title_script: "Le texte en derja", intro_script: "Écrivez les phrases comme vous allez les dire. Chaque phrase devient une scène.",
    title_voice: "Votre voix", intro_voice: "Lisez chaque phrase à voix haute, avec énergie. L'IA change la voix et garde votre accent tunisien.",
    title_actor: "L'acteur", intro_actor: "La même personne apparaît dans toutes les scènes. Recommencez jusqu'à ce que le visage vous plaise.",
    title_scenes: "Les scènes", intro_scenes: "D'abord les images, pour vérifier que le produit est fidèle. Ensuite les clips animés.",
    title_video: "Votre vidéo", intro_video: "Toutes les scènes assemblées avec votre voix et le texte à l'écran, au format 9:16.",
    hint_product: "Ajoutez au moins une photo pour continuer", hint_script: "Choisissez comment écrire le texte",
    hint_voice: "Enregistrez toutes les phrases pour continuer", hint_actor: "Créez l'acteur pour continuer",
    hint_scenes: "Chaque scène a besoin de son clip",
    back: "Retour", continue: "Continuer", save_continue: "Enregistrer et continuer",
    photo: "Photo", remove_photo: "Retirer la photo", add_photos: "Ajouter", drop_photos: "Glissez vos photos ici ou cliquez",
    brand: "Marque", info: "Produits, prix et offre", info_ph: "baggy wa7dou b 49dt, compression b 39dt… (derja, arabizi ou français)",
    photos_added: "Photos ajoutées", photo_removed: "Photo retirée", remove_photo_q: "Retirer cette photo ?",
    remove_photo_text: "Les scènes déjà créées gardent leurs images. Les nouvelles n'utiliseront plus cette photo.",
    own_script: "J'écris moi-même", own_script_sub: "3 phrases à compléter : l'accroche, le produit, le prix.",
    claude_script: "Claude l'écrit pour moi", claude_script_sub: "À partir de vos photos et de vos infos. Vous corrigez ensuite.",
    claude_off: "Ajoutez la clé ANTHROPIC_API_KEY dans .env pour utiliser cette option",
    claude_writing: "Claude écrit le texte…",
    line: "Phrase", no_voice: "Sans voix", delete_line: "Supprimer la phrase", add_line: "Ajouter une phrase",
    restart_empty: "Recommencer à vide", claude_rewrite: "Faire réécrire par Claude",
    advanced: "Scènes et acteur", advanced_sub: "· {n} scènes · optionnel",
    actor_desc: "Description de l'acteur (en anglais)", scene: "Scène", scene_type: "Type de scène",
    talking: "Face caméra", broll: "Plan produit", move_up: "Monter", delete_scene: "Supprimer la scène",
    what_we_see: "Ce qu'on voit (en anglais)", how_moves: "Mouvement (en anglais)", on_screen: "Texte à l'écran", seconds: "Secondes",
    add_broll: "Ajouter un plan produit",
    empty_q: "Repartir d'un texte vide ?", empty_text: "Vos phrases actuelles seront remplacées quand vous enregistrez.", start_empty: "Repartir à vide",
    replace_q: "Remplacer votre texte ?", replace_text: "Claude écrit un nouveau texte et remplace vos phrases actuelles.", replace: "Remplacer",
    script_saved: "Texte enregistré",
    ai_voice: "Voix IA", loading: "Chargement…", record: "Enregistrer", record_again: "Réenregistrer", stop: "Arrêter",
    your_rec: "Votre enregistrement", upload_audio: "ou importer un fichier audio", convert_again: "Reconvertir",
    voice_changed: "Voix changée. Cliquez sur « Reconvertir » pour l'entendre.",
    no_mic: "Micro indisponible. Autorisez-le dans le navigateur, ou importez un fichier audio.",
    line_saved: "Phrase {n} enregistrée. Conversion de la voix…",
    no_actor: "Pas encore d'acteur", make_actor: "Créer l'acteur", new_actor: "Créer un autre acteur",
    actor_cost: "≈ {v} TND par essai", actor_note: "Changer d'acteur plus tard oblige à refaire les images des scènes.",
    phase_images: "Images", phase_clips: "Clips animés",
    make_n_images: "Créer {n} image(s)", all_images_done: "Images prêtes", make_n_clips: "Créer {n} clip(s)", all_clips_done: "Clips prêts",
    check_product: "Vérifiez chaque image : même personne, même produit (coupe, couleur, détails) ? Sinon, refaites-la avant de créer les clips.",
    clips_slow: "Un clip face caméra prend 2 à 5 minutes. Vous pouvez laisser la page ouverte et revenir.",
    image: "Image", clip: "Clip", make_image: "Créer l'image", redo_image: "Refaire l'image", make_clip: "Créer le clip", redo_clip: "Refaire le clip",
    need_image: "Créez d'abord l'image", need_voice: "Enregistrez d'abord cette phrase",
    video_here: "Votre pub apparaîtra ici", build: "Assembler la vidéo", build_again: "Réassembler", download: "Télécharger le MP4",
    add_music: "Ajouter une musique", music_rights: "Utilisez uniquement une musique dont vous avez les droits.",
    music_added: "Musique ajoutée", music_removed: "Musique retirée",
    cost_title: "Coût de cette pub", total: "Total", cost_mock: "Le mode test est gratuit.",
    cost_note: "Estimation selon les tarifs de .env. Comparez avec vos factures fal.ai et ElevenLabs.",
    label_ai: "Avant de publier sur Meta ou TikTok, cochez l'étiquette « contenu généré par l'IA ».",
    cost_script: "Texte (Claude)", cost_voice_line: "Voix", cost_actor_image: "Acteur", cost_scene_image: "Images des scènes",
    cost_scene_lip_sync: "Clips face caméra", cost_scene_b_roll: "Plans produit",
    // --- account
    logout: "Se déconnecter", account: "Compte",
    // --- homepage
    nav_how: "Comment ça marche", nav_why: "Pourquoi chouflyAd", nav_faq: "Questions",
    login: "Se connecter", signup: "Créer un compte", start_free: "Créer mon compte", open_app: "Ouvrir l'app",
    lp_title: "Des pubs vidéo qui parlent comme vos clients",
    lp_sub: "Ajoutez les photos de votre produit et enregistrez votre texte en derja. chouflyAd crée l'acteur, les scènes et la vidéo, prête pour TikTok, Instagram et Facebook.",
    lp_how_title: "Une pub en quatre étapes",
    lp_s1_t: "Votre produit", lp_s1_d: "Une ou plusieurs photos nettes, et vos prix et offres écrits comme vous voulez : derja, arabizi ou français.",
    lp_s2_t: "Le texte en derja", lp_s2_d: "Écrivez les phrases vous-même, ou laissez Claude proposer un texte que vous corrigez.",
    lp_s3_t: "Votre voix", lp_s3_d: "Lisez chaque phrase dans le navigateur. La voix devient professionnelle, l'accent reste le vôtre.",
    lp_s4_t: "La vidéo", lp_s4_d: "Un acteur IA porte votre produit, ses lèvres suivent votre voix, et tout est assemblé en 9:16.",
    lp_why_title: "Fait pour le marché tunisien",
    lp_w1_t: "La vraie derja", lp_w1_d: "Pas d'arabe standard, pas d'accent du Machrek. C'est vous qui parlez, l'IA ne fait que changer le timbre.",
    lp_w2_t: "Le coût sous les yeux", lp_w2_d: "Chaque pub affiche ce qu'elle a coûté, étape par étape, en dinars.",
    lp_w3_t: "Sans tournage", lp_w3_d: "Pas de caméra, pas de studio, pas d'acteur à payer. Refaites une scène autant de fois que nécessaire.",
    lp_faq_title: "Questions fréquentes",
    lp_q1: "Les vidéos sont-elles générées par l'IA ?", lp_a1: "Oui : l'acteur, les images et les mouvements sont générés. Indiquez-le en publiant, Meta et TikTok le demandent.",
    lp_q2: "Dois-je enregistrer ma voix ?", lp_a2: "Oui, c'est ce qui garde l'accent tunisien. Vous pouvez aussi importer un fichier audio.",
    lp_q3: "Combien coûte une pub ?", lp_a3: "Le coût dépend du nombre de scènes et des essais. Il est affiché pour chaque pub. Les formules seront annoncées bientôt.",
    lp_q4: "Puis-je utiliser mes propres photos de produit ?", lp_a4: "Oui, c'est même indispensable : l'IA recopie vos photos dans chaque scène. Vérifiez chaque image avant de créer les clips.",
    lp_cta_title: "Prêt pour votre première pub ?", lp_cta_sub: "Créez votre compte et commencez avec les photos de votre produit.",
    lp_rights: "Tous droits réservés.",
    phone_tag: "Voix : votre accent",
    // --- login / sign up
    auth_login_title: "Bon retour", auth_signup_title: "Créez votre compte",
    auth_login_sub: "Connectez-vous pour retrouver vos pubs.", auth_signup_sub: "Quelques secondes, puis vous créez votre première pub.",
    f_name: "Votre nom", f_email: "E-mail", f_password: "Mot de passe", f_password_hint: "8 caractères minimum",
    no_account: "Pas encore de compte ?", have_account: "Déjà un compte ?", back_home: "Retour à l'accueil",
    err_bad_email: "Cette adresse e-mail n'est pas valide.", err_weak_password: "Le mot de passe doit contenir au moins 8 caractères.",
    err_email_taken: "Un compte existe déjà avec cet e-mail. Connectez-vous.", err_bad_credentials: "E-mail ou mot de passe incorrect.",
    err_too_many_attempts: "Trop d'essais. Réessayez dans 10 minutes.", err_generic: "Une erreur est survenue. Réessayez.",
    // --- consent, account, legal
    privacy_link: "Politique de confidentialité", terms_link: "Conditions d'utilisation",
    accept_a: "J'accepte les", accept_and: "et la",
    err_terms_required: "Acceptez les conditions d'utilisation et la politique de confidentialité pour créer un compte.",
    my_account: "Mon compte", account_since: "Compte créé le {d}",
    export_title: "Télécharger mes données", export_sub: "Un fichier zip avec votre compte, la progression de chaque pub et tous ses fichiers.",
    export_btn: "Télécharger (zip)",
    delete_title: "Supprimer mon compte", delete_sub: "Supprime votre compte, toutes vos pubs et tous leurs fichiers de nos serveurs. Impossible d'annuler.",
    delete_pw: "Votre mot de passe, pour confirmer", delete_btn: "Supprimer définitivement",
    err_bad_password: "Mot de passe incorrect.", err_ads_busy: "Une pub est encore en cours de création. Attendez la fin, puis réessayez.",
    close: "Fermer", account_deleted: "Compte supprimé.",
    terms_q_title: "Avant de continuer", terms_q_text: "Pour utiliser chouflyAd, acceptez les conditions d'utilisation et la politique de confidentialité.",
    accept_continue: "J'accepte et je continue",
    voice_q_title: "Avant d'enregistrer", voice_q_text: "Votre enregistrement est envoyé à ElevenLabs pour produire la voix de la pub.",
    voice_q_check: "Je confirme que c'est ma voix, ou que la personne enregistrée m'a donné son accord écrit.",
    confirm: "Confirmer", voice_ready: "Merci. Appuyez sur le bouton rouge quand vous êtes prêt.",
    // --- sidebar, styles, help
    recent: "Récentes", help: "Aide", fold_menu: "Réduire le menu", unfold_menu: "Agrandir le menu", open_menu: "Ouvrir le menu",
    style: "Style", style_cool: "Cool", style_pro: "Pro",
    st_draft: "En préparation", st_working: "Création en cours", st_ready: "Vidéo prête", st_error: "Une étape a échoué",
    help_title: "Réussir sa pub",
    help_t1: "Les photos", help_d1: "Le produit de face, à la lumière du jour, sur un fond uni. Deux ou trois photos nettes suffisent.",
    help_t2: "Le texte", help_d2: "Une phrase courte par scène. La première doit arrêter le scroll dans les 3 premières secondes.",
    help_t3: "La voix", help_d3: "Une pièce calme, le micro à 20 cm. Parlez avec énergie, comme à un client devant vous.",
    help_t4: "Les images", help_d4: "Avant de créer les clips, vérifiez le produit dans chaque image. Refaire une image coûte bien moins cher qu'un clip.",
    help_t5: "La publication", help_d5: "Sur Meta et TikTok, activez l'étiquette « contenu généré par l'IA ».",
    settings: "Paramètres", appearance: "Apparence", style_sub: "La présentation de l'application.",
    style_pro_d: "Menu à gauche avec vos pubs récentes.", style_cool_d: "Barre en haut et grand titre centré.",
    language: "Langue", language_sub: "La langue de l'interface. Le texte des pubs reste en derja.",
    member_since: "Membre depuis", documents: "Documents",
  },
  en: {
    cur: "TND", working: "In progress", done: "Ready", failed: "Failed", delete: "Delete", cancel: "Cancel", remove: "Remove",
    my_ads: "My ads", ad_name: "Ad name", name_saved: "Name saved", saved: "Saved",
    mode_test: "Test mode · free", mode_real: "Live mode · uses your credits",
    home_title: "Your video ad, in Tunisian Derja",
    home_sub: "Your product photos and your voice. The AI creates the actor, the scenes and the video.",
    new_ad: "New ad", new_ad_name: "New ad", your_ads: "Your ads",
    no_ads: "No ads yet. Click “New ad” to start.",
    no_preview: "No preview yet", ad_ready: "Video ready", next_step: "Next step:",
    delete_ad: "Delete ad", delete_ad_q: "Delete “{name}”?",
    delete_ad_text: "This ad's photos, recordings, images, clips and videos will be deleted from your computer. This can't be undone.",
    ad_deleted: "Ad deleted",
    steps: "Steps", step_of: "Step {n} of 6",
    step_product: "Product", step_script: "Script", step_voice: "Voice", step_actor: "Actor", step_scenes: "Scenes", step_video: "Video",
    title_product: "Your product", intro_product: "Sharp photos, from the front, on a plain background. The AI copies them into every scene.",
    title_script: "The script in Derja", intro_script: "Write the lines the way you'll say them. Each line becomes a scene.",
    title_voice: "Your voice", intro_voice: "Read each line out loud, with energy. The AI changes the voice and keeps your Tunisian accent.",
    title_actor: "The actor", intro_actor: "The same person appears in every scene. Try again until you like the face.",
    title_scenes: "The scenes", intro_scenes: "Images first, to check the product looks right. Then the animated clips.",
    title_video: "Your video", intro_video: "All the scenes put together with your voice and on-screen text, in 9:16.",
    hint_product: "Add at least one photo to continue", hint_script: "Choose how to write the script",
    hint_voice: "Record every line to continue", hint_actor: "Create the actor to continue",
    hint_scenes: "Each scene needs its clip",
    back: "Back", continue: "Continue", save_continue: "Save and continue",
    photo: "Photo", remove_photo: "Remove photo", add_photos: "Add", drop_photos: "Drop your photos here or click",
    brand: "Brand", info: "Products, prices and offer", info_ph: "baggy wa7dou b 49dt, compression b 39dt… (Derja, Arabizi, French or English)",
    photos_added: "Photos added", photo_removed: "Photo removed", remove_photo_q: "Remove this photo?",
    remove_photo_text: "Scenes already created keep their images. New ones won't use this photo.",
    own_script: "I'll write it myself", own_script_sub: "3 lines to fill in: the hook, the product, the price.",
    claude_script: "Let Claude write it", claude_script_sub: "From your photos and details. You edit it afterwards.",
    claude_off: "Add the ANTHROPIC_API_KEY key to .env to use this option",
    claude_writing: "Claude is writing the script…",
    line: "Line", no_voice: "No voice", delete_line: "Delete line", add_line: "Add a line",
    restart_empty: "Start over empty", claude_rewrite: "Have Claude rewrite it",
    advanced: "Scenes and actor", advanced_sub: "· {n} scenes · optional",
    actor_desc: "Actor description (in English)", scene: "Scene", scene_type: "Scene type",
    talking: "Talking to camera", broll: "Product shot", move_up: "Move up", delete_scene: "Delete scene",
    what_we_see: "What we see (in English)", how_moves: "Movement (in English)", on_screen: "On-screen text", seconds: "Seconds",
    add_broll: "Add a product shot",
    empty_q: "Start from an empty script?", empty_text: "Your current lines will be replaced when you save.", start_empty: "Start empty",
    replace_q: "Replace your script?", replace_text: "Claude writes a new script and replaces your current lines.", replace: "Replace",
    script_saved: "Script saved",
    ai_voice: "AI voice", loading: "Loading…", record: "Record", record_again: "Record again", stop: "Stop",
    your_rec: "Your recording", upload_audio: "or upload an audio file", convert_again: "Convert again",
    voice_changed: "Voice changed. Click “Convert again” to hear it.",
    no_mic: "Microphone unavailable. Allow it in your browser, or upload an audio file.",
    line_saved: "Line {n} recorded. Converting the voice…",
    no_actor: "No actor yet", make_actor: "Create the actor", new_actor: "Create another actor",
    actor_cost: "≈ {v} TND per try", actor_note: "Changing the actor later means redoing the scene images.",
    phase_images: "Images", phase_clips: "Animated clips",
    make_n_images: "Create {n} image(s)", all_images_done: "Images ready", make_n_clips: "Create {n} clip(s)", all_clips_done: "Clips ready",
    check_product: "Check each image: same person, same product (cut, colour, details)? If not, redo it before creating the clips.",
    clips_slow: "A talking clip takes 2 to 5 minutes. You can leave the page open and come back.",
    image: "Image", clip: "Clip", make_image: "Create image", redo_image: "Redo image", make_clip: "Create clip", redo_clip: "Redo clip",
    need_image: "Create the image first", need_voice: "Record this line first",
    video_here: "Your ad will appear here", build: "Put the video together", build_again: "Put it together again", download: "Download the MP4",
    add_music: "Add music", music_rights: "Only use music you have the rights to.",
    music_added: "Music added", music_removed: "Music removed",
    cost_title: "Cost of this ad", total: "Total", cost_mock: "Test mode is free.",
    cost_note: "Estimate based on the prices in .env. Compare with your fal.ai and ElevenLabs bills.",
    label_ai: "Before posting on Meta or TikTok, turn on the “AI-generated content” label.",
    cost_script: "Script (Claude)", cost_voice_line: "Voice", cost_actor_image: "Actor", cost_scene_image: "Scene images",
    cost_scene_lip_sync: "Talking clips", cost_scene_b_roll: "Product shots",
    // --- account
    logout: "Log out", account: "Account",
    // --- homepage
    nav_how: "How it works", nav_why: "Why chouflyAd", nav_faq: "Questions",
    login: "Log in", signup: "Sign up", start_free: "Create my account", open_app: "Open the app",
    lp_title: "Video ads that talk like your customers",
    lp_sub: "Add your product photos and record your script in Derja. chouflyAd creates the actor, the scenes and the video, ready for TikTok, Instagram and Facebook.",
    lp_how_title: "An ad in four steps",
    lp_s1_t: "Your product", lp_s1_d: "One or more sharp photos, plus your prices and offers written however you like: Derja, Arabizi, French or English.",
    lp_s2_t: "The script in Derja", lp_s2_d: "Write the lines yourself, or let Claude suggest a script that you edit.",
    lp_s3_t: "Your voice", lp_s3_d: "Read each line in the browser. The voice sounds professional, and the accent stays yours.",
    lp_s4_t: "The video", lp_s4_d: "An AI actor wears your product, their lips follow your voice, and everything is put together in 9:16.",
    lp_why_title: "Made for the Tunisian market",
    lp_w1_t: "Real Derja", lp_w1_d: "No Modern Standard Arabic, no Levantine accent. You do the talking; the AI only changes the tone of voice.",
    lp_w2_t: "The cost in plain sight", lp_w2_d: "Every ad shows what it cost, step by step, in dinars.",
    lp_w3_t: "No filming", lp_w3_d: "No camera, no studio, no actor to pay. Redo a scene as many times as you need.",
    lp_faq_title: "Frequently asked questions",
    lp_q1: "Are the videos AI-generated?", lp_a1: "Yes: the actor, the images and the movements are generated. Say so when you post; Meta and TikTok ask for it.",
    lp_q2: "Do I have to record my voice?", lp_a2: "Yes, that's what keeps the Tunisian accent. You can also upload an audio file.",
    lp_q3: "How much does an ad cost?", lp_a3: "It depends on the number of scenes and tries. The cost is shown for every ad. Plans will be announced soon.",
    lp_q4: "Can I use my own product photos?", lp_a4: "Yes, you need to: the AI copies your photos into every scene. Check each image before creating the clips.",
    lp_cta_title: "Ready for your first ad?", lp_cta_sub: "Create your account and start with your product photos.",
    lp_rights: "All rights reserved.",
    phone_tag: "Voice: your accent",
    // --- login / sign up
    auth_login_title: "Welcome back", auth_signup_title: "Create your account",
    auth_login_sub: "Log in to get back to your ads.", auth_signup_sub: "A few seconds, then you make your first ad.",
    f_name: "Your name", f_email: "Email", f_password: "Password", f_password_hint: "At least 8 characters",
    no_account: "No account yet?", have_account: "Already have an account?", back_home: "Back to home",
    err_bad_email: "This email address isn't valid.", err_weak_password: "The password needs at least 8 characters.",
    err_email_taken: "An account already exists with this email. Log in instead.", err_bad_credentials: "Wrong email or password.",
    err_too_many_attempts: "Too many tries. Try again in 10 minutes.", err_generic: "Something went wrong. Try again.",
    // --- consent, account, legal
    privacy_link: "Privacy policy", terms_link: "Terms of use",
    accept_a: "I accept the", accept_and: "and the",
    err_terms_required: "Accept the terms of use and the privacy policy to create an account.",
    my_account: "My account", account_since: "Account created on {d}",
    export_title: "Download my data", export_sub: "A zip file with your account, each ad's progress and all its files.",
    export_btn: "Download (zip)",
    delete_title: "Delete my account", delete_sub: "Deletes your account, all your ads and all their files from our servers. This can't be undone.",
    delete_pw: "Your password, to confirm", delete_btn: "Delete permanently",
    err_bad_password: "Wrong password.", err_ads_busy: "An ad is still being created. Wait until it's done, then try again.",
    close: "Close", account_deleted: "Account deleted.",
    terms_q_title: "Before you continue", terms_q_text: "To use chouflyAd, accept the terms of use and the privacy policy.",
    accept_continue: "I accept and continue",
    voice_q_title: "Before you record", voice_q_text: "Your recording is sent to ElevenLabs to produce the ad's voice.",
    voice_q_check: "I confirm this is my voice, or that the person recorded gave me their written consent.",
    confirm: "Confirm", voice_ready: "Thanks. Press the red button when you're ready.",
    // --- sidebar, styles, help
    recent: "Recent", help: "Help", fold_menu: "Collapse menu", unfold_menu: "Expand menu", open_menu: "Open menu",
    style: "Style", style_cool: "Cool", style_pro: "Pro",
    st_draft: "In preparation", st_working: "Being created", st_ready: "Video ready", st_error: "A step failed",
    help_title: "Making a good ad",
    help_t1: "Photos", help_d1: "The product from the front, in daylight, on a plain background. Two or three sharp photos are enough.",
    help_t2: "Script", help_d2: "One short line per scene. The first one has to stop the scroll in the first 3 seconds.",
    help_t3: "Voice", help_d3: "A quiet room, the mic about 20 cm away. Talk with energy, as if a customer were in front of you.",
    help_t4: "Images", help_d4: "Before creating the clips, check the product in every image. Redoing an image costs far less than a clip.",
    help_t5: "Publishing", help_d5: "On Meta and TikTok, turn on the “AI-generated content” label.",
    settings: "Settings", appearance: "Appearance", style_sub: "How the app is laid out.",
    style_pro_d: "Menu on the left with your recent ads.", style_cool_d: "Top bar and a big centred title.",
    language: "Language", language_sub: "The interface language. Ad scripts stay in Derja.",
    member_since: "Member since", documents: "Documents",
  },
  ar: {
    cur: "د.ت", working: "جارٍ العمل", done: "جاهز", failed: "فشل", delete: "حذف", cancel: "إلغاء", remove: "إزالة",
    my_ads: "إعلاناتي", ad_name: "اسم الإعلان", name_saved: "تم حفظ الاسم", saved: "تم الحفظ",
    mode_test: "وضع التجربة · مجاني", mode_real: "الوضع الحقيقي · يستعمل رصيدك",
    home_title: "إعلانك بالفيديو، بالدارجة التونسية",
    home_sub: "صور منتوجك وصوتك. الذكاء الاصطناعي يصنع الممثل والمشاهد والفيديو.",
    new_ad: "إعلان جديد", new_ad_name: "إعلان جديد", your_ads: "إعلاناتك",
    no_ads: "لا توجد إعلانات بعد. اضغط على «إعلان جديد» للبدء.",
    no_preview: "لا توجد معاينة بعد", ad_ready: "الفيديو جاهز", next_step: "الخطوة التالية:",
    delete_ad: "حذف الإعلان", delete_ad_q: "حذف «{name}»؟",
    delete_ad_text: "سيتم حذف صور هذا الإعلان وتسجيلاته وصوره ومقاطعه وفيديوهاته من حاسوبك. لا يمكن التراجع.",
    ad_deleted: "تم حذف الإعلان",
    steps: "الخطوات", step_of: "الخطوة {n} من 6",
    step_product: "المنتوج", step_script: "النص", step_voice: "الصوت", step_actor: "الممثل", step_scenes: "المشاهد", step_video: "الفيديو",
    title_product: "منتوجك", intro_product: "صور واضحة، من الأمام، على خلفية بسيطة. الذكاء الاصطناعي ينقلها في كل مشهد.",
    title_script: "النص بالدارجة", intro_script: "اكتب الجمل كما ستقولها. كل جملة تصبح مشهدًا.",
    title_voice: "صوتك", intro_voice: "اقرأ كل جملة بصوت عالٍ وبحماس. الذكاء الاصطناعي يغيّر الصوت ويحافظ على لهجتك التونسية.",
    title_actor: "الممثل", intro_actor: "نفس الشخص يظهر في كل المشاهد. أعد المحاولة حتى يعجبك الوجه.",
    title_scenes: "المشاهد", intro_scenes: "أولًا الصور، للتأكد من أن المنتوج مطابق. بعدها المقاطع المتحركة.",
    title_video: "الفيديو", intro_video: "كل المشاهد مجمّعة مع صوتك والنص على الشاشة، بصيغة 9:16.",
    hint_product: "أضف صورة واحدة على الأقل للمتابعة", hint_script: "اختر طريقة كتابة النص",
    hint_voice: "سجّل كل الجمل للمتابعة", hint_actor: "اصنع الممثل للمتابعة", hint_scenes: "كل مشهد يحتاج إلى مقطعه",
    back: "رجوع", continue: "متابعة", save_continue: "حفظ ومتابعة",
    photo: "صورة", remove_photo: "إزالة الصورة", add_photos: "إضافة", drop_photos: "اسحب صورك هنا أو اضغط",
    brand: "العلامة التجارية", info: "المنتوجات والأسعار والعرض", info_ph: "baggy wa7dou b 49dt، compression b 39dt… (دارجة، عربيزي أو فرنسية)",
    photos_added: "تمت إضافة الصور", photo_removed: "تمت إزالة الصورة", remove_photo_q: "إزالة هذه الصورة؟",
    remove_photo_text: "المشاهد التي صُنعت تحتفظ بصورها. الصور الجديدة لن تستعمل هذه الصورة.",
    own_script: "أكتب النص بنفسي", own_script_sub: "3 جمل لتكملتها: الجملة الأولى، المنتوج، السعر.",
    claude_script: "Claude يكتبه لي", claude_script_sub: "انطلاقًا من صورك ومعلوماتك. ثم تصحّحه أنت.",
    claude_off: "أضف المفتاح ANTHROPIC_API_KEY في ملف ‎.env‎ لاستعمال هذا الخيار",
    claude_writing: "Claude يكتب النص…",
    line: "جملة", no_voice: "بدون صوت", delete_line: "حذف الجملة", add_line: "إضافة جملة",
    restart_empty: "البدء من جديد", claude_rewrite: "إعادة الكتابة بواسطة Claude",
    advanced: "المشاهد والممثل", advanced_sub: "· {n} مشاهد · اختياري",
    actor_desc: "وصف الممثل (بالإنجليزية)", scene: "مشهد", scene_type: "نوع المشهد",
    talking: "أمام الكاميرا", broll: "لقطة المنتوج", move_up: "إلى الأعلى", delete_scene: "حذف المشهد",
    what_we_see: "ما يظهر (بالإنجليزية)", how_moves: "الحركة (بالإنجليزية)", on_screen: "نص على الشاشة", seconds: "ثوانٍ",
    add_broll: "إضافة لقطة منتوج",
    empty_q: "البدء بنص فارغ؟", empty_text: "سيتم استبدال جملك الحالية عند الحفظ.", start_empty: "البدء من جديد",
    replace_q: "استبدال نصك؟", replace_text: "Claude سيكتب نصًا جديدًا ويستبدل جملك الحالية.", replace: "استبدال",
    script_saved: "تم حفظ النص",
    ai_voice: "صوت الذكاء الاصطناعي", loading: "جارٍ التحميل…", record: "تسجيل", record_again: "إعادة التسجيل", stop: "إيقاف",
    your_rec: "تسجيلك", upload_audio: "أو استيراد ملف صوتي", convert_again: "إعادة التحويل",
    voice_changed: "تم تغيير الصوت. اضغط «إعادة التحويل» لسماعه.",
    no_mic: "الميكروفون غير متاح. اسمح به في المتصفح، أو استورد ملفًا صوتيًا.",
    line_saved: "تم حفظ الجملة {n}. جارٍ تحويل الصوت…",
    no_actor: "لا يوجد ممثل بعد", make_actor: "اصنع الممثل", new_actor: "اصنع ممثلًا آخر",
    actor_cost: "≈ {v} د.ت لكل محاولة", actor_note: "تغيير الممثل لاحقًا يتطلب إعادة صور المشاهد.",
    phase_images: "الصور", phase_clips: "المقاطع المتحركة",
    make_n_images: "اصنع {n} صورة", all_images_done: "الصور جاهزة", make_n_clips: "اصنع {n} مقطع", all_clips_done: "المقاطع جاهزة",
    check_product: "تحقّق من كل صورة: نفس الشخص، نفس المنتوج (القصّة، اللون، التفاصيل)؟ وإلا أعدها قبل صنع المقاطع.",
    clips_slow: "مقطع أمام الكاميرا يأخذ من 2 إلى 5 دقائق. يمكنك ترك الصفحة مفتوحة والعودة لاحقًا.",
    image: "صورة", clip: "مقطع", make_image: "اصنع الصورة", redo_image: "أعد الصورة", make_clip: "اصنع المقطع", redo_clip: "أعد المقطع",
    need_image: "اصنع الصورة أولًا", need_voice: "سجّل هذه الجملة أولًا",
    video_here: "سيظهر إعلانك هنا", build: "تجميع الفيديو", build_again: "إعادة التجميع", download: "تنزيل MP4",
    add_music: "إضافة موسيقى", music_rights: "استعمل فقط موسيقى لديك حق استعمالها.",
    music_added: "تمت إضافة الموسيقى", music_removed: "تمت إزالة الموسيقى",
    cost_title: "تكلفة هذا الإعلان", total: "المجموع", cost_mock: "وضع التجربة مجاني.",
    cost_note: "تقدير حسب الأسعار في ملف ‎.env‎. قارنه بفواتير fal.ai وElevenLabs.",
    label_ai: "قبل النشر على Meta أو TikTok، فعّل علامة «محتوى مُنشأ بالذكاء الاصطناعي».",
    cost_script: "النص (Claude)", cost_voice_line: "الصوت", cost_actor_image: "الممثل", cost_scene_image: "صور المشاهد",
    cost_scene_lip_sync: "مقاطع أمام الكاميرا", cost_scene_b_roll: "لقطات المنتوج",
    // --- account
    logout: "تسجيل الخروج", account: "الحساب",
    // --- homepage
    nav_how: "كيف يعمل", nav_why: "لماذا chouflyAd", nav_faq: "أسئلة",
    login: "تسجيل الدخول", signup: "إنشاء حساب", start_free: "أنشئ حسابي", open_app: "افتح التطبيق",
    lp_title: "إعلانات فيديو تحكي كيف حرفاءك",
    lp_sub: "أضف صور منتوجك وسجّل نصّك بالدارجة. chouflyAd يصنع الممثل والمشاهد والفيديو، جاهز لـTikTok وInstagram وFacebook.",
    lp_how_title: "إعلان في أربع خطوات",
    lp_s1_t: "منتوجك", lp_s1_d: "صورة واضحة أو أكثر، وأسعارك وعروضك مكتوبة كما تريد: دارجة، عربيزي أو فرنسية.",
    lp_s2_t: "النص بالدارجة", lp_s2_d: "اكتب الجمل بنفسك، أو اترك Claude يقترح نصًا وتصحّحه أنت.",
    lp_s3_t: "صوتك", lp_s3_d: "اقرأ كل جملة في المتصفح. الصوت يصبح احترافيًا واللهجة تبقى لهجتك.",
    lp_s4_t: "الفيديو", lp_s4_d: "ممثل بالذكاء الاصطناعي يلبس منتوجك، شفتاه تتبعان صوتك، وكل شيء يُجمّع بصيغة 9:16.",
    lp_why_title: "مصنوع للسوق التونسية",
    lp_w1_t: "الدارجة الحقيقية", lp_w1_d: "لا عربية فصحى ولا لهجة مشرقية. أنت من يتكلم، والذكاء الاصطناعي يغيّر نبرة الصوت فقط.",
    lp_w2_t: "التكلفة أمام عينيك", lp_w2_d: "كل إعلان يعرض كم كلّف، خطوة بخطوة، بالدينار.",
    lp_w3_t: "بدون تصوير", lp_w3_d: "لا كاميرا ولا استوديو ولا ممثل تدفع له. أعد أي مشهد كلما احتجت.",
    lp_faq_title: "أسئلة متكررة",
    lp_q1: "هل الفيديوهات مُنشأة بالذكاء الاصطناعي؟", lp_a1: "نعم: الممثل والصور والحركات مُنشأة. أشر إلى ذلك عند النشر، Meta وTikTok يطلبان ذلك.",
    lp_q2: "هل يجب أن أسجّل صوتي؟", lp_a2: "نعم، هذا ما يحافظ على اللهجة التونسية. يمكنك أيضًا استيراد ملف صوتي.",
    lp_q3: "كم يكلّف الإعلان؟", lp_a3: "التكلفة تتبع عدد المشاهد والمحاولات، وتُعرض لكل إعلان. سيتم الإعلان عن العروض قريبًا.",
    lp_q4: "هل أستعمل صور منتوجي؟", lp_a4: "نعم، وهذا ضروري: الذكاء الاصطناعي ينقل صورك في كل مشهد. تحقّق من كل صورة قبل صنع المقاطع.",
    lp_cta_title: "جاهز لإعلانك الأول؟", lp_cta_sub: "أنشئ حسابك وابدأ بصور منتوجك.",
    lp_rights: "جميع الحقوق محفوظة.",
    phone_tag: "الصوت: لهجتك",
    // --- login / sign up
    auth_login_title: "مرحبًا بعودتك", auth_signup_title: "أنشئ حسابك",
    auth_login_sub: "سجّل الدخول لتجد إعلاناتك.", auth_signup_sub: "بضع ثوانٍ، ثم تصنع إعلانك الأول.",
    f_name: "اسمك", f_email: "البريد الإلكتروني", f_password: "كلمة المرور", f_password_hint: "8 أحرف على الأقل",
    no_account: "ليس لديك حساب؟", have_account: "لديك حساب؟", back_home: "العودة إلى الصفحة الرئيسية",
    err_bad_email: "هذا البريد الإلكتروني غير صالح.", err_weak_password: "يجب أن تحتوي كلمة المرور على 8 أحرف على الأقل.",
    err_email_taken: "يوجد حساب بهذا البريد. سجّل الدخول.", err_bad_credentials: "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
    err_too_many_attempts: "محاولات كثيرة. أعد المحاولة بعد 10 دقائق.", err_generic: "حدث خطأ. أعد المحاولة.",
    // --- consent, account, legal
    privacy_link: "سياسة الخصوصية", terms_link: "شروط الاستعمال",
    accept_a: "أوافق على", accept_and: "و",
    err_terms_required: "وافق على شروط الاستعمال وسياسة الخصوصية لإنشاء حساب.",
    my_account: "حسابي", account_since: "تم إنشاء الحساب في {d}",
    export_title: "تنزيل معطياتي", export_sub: "ملف zip فيه حسابك وتقدّم كل إعلان وكل ملفاته.",
    export_btn: "تنزيل (zip)",
    delete_title: "حذف حسابي", delete_sub: "يحذف حسابك وكل إعلاناتك وكل ملفاتها من خوادمنا. لا يمكن التراجع.",
    delete_pw: "كلمة مرورك، للتأكيد", delete_btn: "حذف نهائي",
    err_bad_password: "كلمة المرور غير صحيحة.", err_ads_busy: "إعلان ما زال قيد الإنشاء. انتظر حتى ينتهي ثم أعد المحاولة.",
    close: "إغلاق", account_deleted: "تم حذف الحساب.",
    terms_q_title: "قبل المتابعة", terms_q_text: "لاستعمال chouflyAd، وافق على شروط الاستعمال وسياسة الخصوصية.",
    accept_continue: "أوافق وأتابع",
    voice_q_title: "قبل التسجيل", voice_q_text: "يُرسَل تسجيلك إلى ElevenLabs لإنتاج صوت الإعلان.",
    voice_q_check: "أؤكد أن هذا صوتي، أو أن الشخص المسجَّل أعطاني موافقته كتابيًا.",
    confirm: "تأكيد", voice_ready: "شكرًا. اضغط على الزر الأحمر عندما تكون جاهزًا.",
    // --- sidebar, styles, help
    recent: "الأخيرة", help: "مساعدة", fold_menu: "تصغير القائمة", unfold_menu: "توسيع القائمة", open_menu: "فتح القائمة",
    style: "النمط", style_cool: "Cool", style_pro: "Pro",
    st_draft: "قيد التحضير", st_working: "جارٍ الإنشاء", st_ready: "الفيديو جاهز", st_error: "فشلت إحدى الخطوات",
    help_title: "كيف تنجح إعلانك",
    help_t1: "الصور", help_d1: "المنتج من الأمام، في ضوء النهار، على خلفية بسيطة. صورتان أو ثلاث صور واضحة تكفي.",
    help_t2: "النص", help_d2: "جملة قصيرة لكل مشهد. الجملة الأولى يجب أن توقف التمرير في الثواني الثلاث الأولى.",
    help_t3: "الصوت", help_d3: "غرفة هادئة، والميكروفون على بعد 20 سم تقريبًا. تكلّم بحماس، كأن الحريف أمامك.",
    help_t4: "الصور المولّدة", help_d4: "قبل إنشاء المقاطع، تحقّق من المنتج في كل صورة. إعادة صورة أرخص بكثير من إعادة مقطع.",
    help_t5: "النشر", help_d5: "على Meta وTikTok، فعّل علامة «محتوى مُنشأ بالذكاء الاصطناعي».",
    settings: "الإعدادات", appearance: "المظهر", style_sub: "طريقة عرض التطبيق.",
    style_pro_d: "قائمة جانبية مع إعلاناتك الأخيرة.", style_cool_d: "شريط في الأعلى وعنوان كبير في الوسط.",
    language: "اللغة", language_sub: "لغة الواجهة. نص الإعلانات يبقى بالدارجة.",
    member_since: "عضو منذ", documents: "الوثائق",
  },
};

const LANGS = [
  { code: "fr", name: "Français" },
  { code: "en", name: "English" },
  { code: "ar", name: "العربية" },
];
const LANG_CODES = LANGS.map((l) => l.code);

// The saved choice wins; otherwise follow the browser (Arabic or English), else French.
function detectLang() {
  try { const saved = localStorage.getItem("lang"); if (LANG_CODES.includes(saved)) return saved; } catch (_) {}
  const nav = (navigator.language || "").slice(0, 2).toLowerCase();
  return LANG_CODES.includes(nav) ? nav : "fr";
}
let LANG = detectLang();
function setLang(l) { LANG = l; try { localStorage.setItem("lang", l); } catch (_) {} }
function t(key, vars = {}) {
  let s = (I18N[LANG] && I18N[LANG][key]) ?? I18N.fr[key] ?? key;
  for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
  return s;
}

// Fills elements marked with data-i18n (text), data-i18n-ph (placeholder) and data-i18n-aria (label).
function applyStatic(root = document) {
  root.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  root.querySelectorAll("[data-i18n-ph]").forEach((el) => (el.placeholder = t(el.dataset.i18nPh)));
  root.querySelectorAll("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
}

// Language menu: every <div class="lang"></div> becomes a button that opens the list of languages.
// Also sets <html lang/dir> and re-runs onChange when the language changes.
let changeLang = () => {};
function initLang(onChange = () => {}) {
  const globe = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>';
  const menus = [...document.querySelectorAll(".lang")];
  const closeAll = () => menus.forEach((m) => { m.classList.remove("open"); m.querySelector(".lang-btn")?.setAttribute("aria-expanded", "false"); });

  menus.forEach((m) => {
    m.innerHTML =
      `<button type="button" class="lang-btn" aria-haspopup="true" aria-expanded="false">${globe}<span class="lang-cur"></span></button>` +
      `<div class="lang-list" role="menu">` +
      LANGS.map((l) => `<button type="button" role="menuitemradio" data-set-lang="${l.code}" lang="${l.code}"${l.code === "ar" ? ' dir="rtl"' : ""}>${l.name}</button>`).join("") +
      `</div>`;
    const btn = m.querySelector(".lang-btn");
    btn.onclick = (e) => {
      e.stopPropagation();
      const open = !m.classList.contains("open");
      closeAll();
      m.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", String(open));
      if (open) m.querySelector(`[data-set-lang="${LANG}"]`)?.focus();
    };
    m.querySelectorAll("[data-set-lang]").forEach((b) => (b.onclick = () => {
      closeAll();
      if (b.dataset.setLang !== LANG) { setLang(b.dataset.setLang); apply(); onChange(); }
      btn.focus();
    }));
  });
  changeLang = (code) => { if (code !== LANG && LANG_CODES.includes(code)) { setLang(code); apply(); onChange(); } };
  document.addEventListener("click", closeAll);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeAll(); });

  function apply() {
    document.documentElement.lang = LANG;
    document.documentElement.dir = LANG === "ar" ? "rtl" : "ltr";
    const name = LANGS.find((l) => l.code === LANG).name;
    menus.forEach((m) => {
      m.querySelector(".lang-cur").textContent = name;
      m.querySelector(".lang-btn").setAttribute("aria-label", `Langue / Language / اللغة : ${name}`);
      m.querySelectorAll("[data-set-lang]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.setLang === LANG)));
    });
    applyStatic();
  }
  apply();
}
