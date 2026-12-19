"""All settings in one place. Values come from the .env file next to README.md (the repository folder)."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]  # the backend folder
REPO = ROOT.parent                          # the repository folder (README.md, .env)
load_dotenv(REPO / ".env")

# --- Storage -----------------------------------------------------------------
def _local_dir(name: str, new: Path | None = None, old: Path | None = None) -> Path:
    """backend/<name>; or <name> in the repository folder, where versions before the backend/ folder kept it,
    while it still holds data and backend/<name> holds none (see docs/setup.md, "Updating from an older version")."""
    new, old = new or ROOT / name, old or REPO / name
    has = lambda d: d.is_dir() and any(p.name != ".keep" for p in d.iterdir())  # noqa: E731
    return old if has(old) and not has(new) else new


# Accounts and every ad's progress live in the database. SQLite on your computer;
# PostgreSQL on a server, e.g. DATABASE_URL=postgresql+psycopg://user:pass@db:5432/chouflyad
DATA_DIR = Path(os.getenv("DATA_DIR") or _local_dir("data"))
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(DATA_DIR / 'chouflyad.db').as_posix()}"
# Media files (photos, recordings, images, clips, videos): one folder per ad.
# On a server this must be a persistent volume.
MEDIA_DIR = Path(os.getenv("MEDIA_DIR") or os.getenv("PROJECTS_DIR") or _local_dir("projects"))
OLD_PLACES = [d for d in (DATA_DIR, MEDIA_DIR) if d.parent == REPO]   # still in the old place: main.py warns
PROJECTS_DIR = MEDIA_DIR  # older name, still used by the media code
# Database used before this version (only read by: python -m app.cli import-legacy)
LEGACY_DB_PATH = DATA_DIR / "choufly.db"
for _d in (MEDIA_DIR, DATA_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# --- Accounts and sessions ----------------------------------------------------
# SECRET_KEY signs the login cookie. Set a long random value in .env before
# opening the app to other people: python -c "import secrets; print(secrets.token_urlsafe(48))"
# Not set: a random key is made once and kept in DATA_DIR/.secret_key (readable by this user only), so the
# cookie can never be signed with a value that is public (it used to fall back to one written in this file).
def _secret_key() -> tuple[str, bool]:
    if os.getenv("SECRET_KEY"):
        return os.environ["SECRET_KEY"], False
    import secrets
    f = DATA_DIR / ".secret_key"
    try:
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        key = f.read_text().strip()
        if len(key) >= 32:
            return key, True
        f.unlink()
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    key = secrets.token_urlsafe(48)
    with os.fdopen(fd, "w") as out:
        out.write(key)
    return key, True


SECRET_KEY, SECRET_KEY_IS_DEFAULT = _secret_key()

# --- Logs ---
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FORMAT = os.getenv("LOG_FORMAT", "text").lower()     # "text" (readable) or "json" (for log tools)
# A rotating log file (5 files of 5 MB). Set LOG_FILE= (empty) to log to the console only.
LOG_FILE = os.getenv("LOG_FILE", str(DATA_DIR / "logs" / "chouflyad.log"))
SESSION_COOKIE = "choufly_session"
SESSION_MAX_AGE = int(os.getenv("SESSION_MAX_AGE_DAYS", "30")) * 24 * 3600
# Set to 1 when the app is served over https (public deployment).
SESSION_HTTPS_ONLY = os.getenv("SESSION_HTTPS_ONLY", "0") == "1"
# --- Email (infrastructure/mailer.py) ---------------------------------------------------------------
# Any SMTP server: an email service (Brevo, Resend, Amazon SES…) when live, Mailpit on your own computer
# (`make mail`: SMTP_HOST=localhost, SMTP_PORT=1025, the emails at http://localhost:8025). No SMTP_HOST: no email
# is sent (a warning is logged), and "forgot password" can't work.
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
# How the connection is protected: starttls (port 587), ssl (port 465), none (Mailpit, port 1025).
SMTP_SECURITY = os.getenv("SMTP_SECURITY", {587: "starttls", 465: "ssl"}.get(SMTP_PORT, "none")).lower()
# Who the emails come from. no-reply: nobody reads answers. The domain must be set up with the email service
# (SPF and DKIM records in its DNS), or the emails land in spam.
MAIL_FROM = os.getenv("MAIL_FROM", "chouflyAd <no-reply@chouflyad.com>")
# The site's address, for the links in the emails. Always this setting, never the address a request came in on:
# a request with a forged address would otherwise send the real user a link to someone else's site.
APP_URL = os.getenv("APP_URL", "http://localhost:5173").rstrip("/")
# How long a "choose a new password" link works.
RESET_LINK_MINUTES = int(os.getenv("RESET_LINK_MINUTES", "30"))

# The API's own documentation (/api/docs, /api/openapi.json): a map of every route. On in test mode, off when
# the app is live (MOCK_MODE=0), so it isn't handed to strangers. API_DOCS=1 or 0 forces it.
API_DOCS = os.getenv("API_DOCS", os.getenv("MOCK_MODE", "1")) == "1"

# MOCK_MODE=1 -> no paid API is called. Everything is faked locally so you can
# test the whole flow for free.
MOCK_MODE = os.getenv("MOCK_MODE", "1") == "1"
# "Claude writes the script for me". Off for now: sellers write their own lines. SCRIPT_AI=1 brings it back.
SCRIPT_AI = os.getenv("SCRIPT_AI", "0") == "1"

# --- API keys -------------------------------------------------------------
# The text AI (scenario planning) goes through OpenRouter: one key, any model -> https://openrouter.ai/keys
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
FAL_KEY = os.getenv("FAL_KEY", "")
if FAL_KEY:
    os.environ["FAL_KEY"] = FAL_KEY  # fal_client reads it from the environment

# --- Text AI (scenario planning, script writing) via OpenRouter ---------
# Any model OpenRouter lists, e.g. anthropic/claude-sonnet-5, google/gemini-2.5-pro, openai/gpt-5.
# It must read images (the product photos are sent with the text).
LLM_MODEL = os.getenv("LLM_MODEL", "anthropic/claude-sonnet-5")
# The cheap model that puts a scene's fields into English for the picture and video models (#49): one short call
# per picture or video, about $0.001.
PROMPT_LLM_MODEL = os.getenv("PROMPT_LLM_MODEL", "anthropic/claude-haiku-5.5")
# how long the prompt AI thinks first ("off", "low", "medium", "high"). Haiku 5.5 thinks by default: with no room
# left its answer was cut and the prompts went as typed, untranslated. Its answer gets PROMPT_MAX_TOKENS in all.
PROMPT_REASONING = os.getenv("PROMPT_REASONING", "low")
PROMPT_MAX_TOKENS = int(os.getenv("PROMPT_MAX_TOKENS", "3000"))
# The crew's director (services/crew.py, #90) plans the whole ad in one answer, so it needs more room than
# the cameraman and the checker (PROMPT_*): about $0.04 an ad. Sonnet, chosen by the user: it plays the
# scenes more naturally than Haiku ($0.003), and an ad's videos cost dollars.
DIRECTOR_MODEL = os.getenv("DIRECTOR_MODEL", "anthropic/claude-sonnet-5.5")
DIRECTOR_REASONING = os.getenv("DIRECTOR_REASONING", "low")
DIRECTOR_MAX_TOKENS = int(os.getenv("DIRECTOR_MAX_TOKENS", "16000"))
# The crew's inspector compares each scene picture with the product's photos, before the video is paid: about $0.02 a
# picture. On 7 known pictures Sonnet found the piping drawn up to the waistband and gave no false alarm; Haiku saw it
# but called it small. "off": pictures aren't checked.
INSPECTOR_MODEL = os.getenv("INSPECTOR_MODEL", "anthropic/claude-sonnet-5.5")
if INSPECTOR_MODEL.lower() in ("", "off", "0", "none"):
    INSPECTOR_MODEL = ""
# the assistant's chat (#54) is free: this many messages a day per account (its AI costs about $0.001-0.002 each)
ASSISTANT_DAILY = int(os.getenv("ASSISTANT_DAILY", "50"))
# ---- Size caps (#72): what goes into a prompt. Two kinds, kept together here:
# - each form field: it goes into the picture and video prompts, and those models work worse with long text;
# - what the free chat sends to its AI, which we pay for (not the seller): the message, the reply, the history and
#   the ad's scenes, re-sent with every message.
# How many scenes or words an ad has is not capped beyond a safety net: the seller pays for what they make.
# Every check reads them here; the frontend gets the field caps from /api/config.
MAX_SCENES = int(os.getenv("MAX_SCENES", "40"))                 # a safety net against abuse, far above a 60 s ad
MAX_WORDS_CHARS = int(os.getenv("MAX_WORDS_CHARS", "500"))      # a scene's words
MAX_SCENARIO_CHARS = int(os.getenv("MAX_SCENARIO_CHARS", "1000"))   # a scene's scenario
MAX_NOTE_CHARS = int(os.getenv("MAX_NOTE_CHARS", "500"))        # a scene's note
MAX_ABOUT_CHARS = int(os.getenv("MAX_ABOUT_CHARS", "1000"))     # what the ad is for: the product, what it is and how it's used (#77)
MAX_PASTE_CHARS = int(os.getenv("MAX_PASTE_CHARS", "6000"))     # a text pasted to be cut into scenes (free, no AI)
MAX_CHAT_CHARS = int(os.getenv("MAX_CHAT_CHARS", "2000"))       # one message to Copilot (a 60 s speech fits)
MAX_REPLY_CHARS = int(os.getenv("MAX_REPLY_CHARS", "600"))      # one reply from Copilot (1 to 3 sentences)
MAX_HISTORY_CHARS = int(os.getenv("MAX_HISTORY_CHARS", "6000")) # the chat Copilot's AI reads back with each message
MAX_STATE_CHARS = int(os.getenv("MAX_STATE_CHARS", "12000"))    # the ad's scenes as Copilot's AI reads them

# the chat's model. Haiku 5.5 was compared with Sonnet 5 on the same messages: as good at making the scenes (it
# follows the rules more reliably, Derja about the same), faster and about 20 times cheaper.
ASSISTANT_MODEL = os.getenv("ASSISTANT_MODEL", "anthropic/claude-haiku-5.5")
# how long the chat's AI thinks before it answers: low (the default), medium, high, or off. Measured on Sonnet 5:
# its own default thinks about 15 s before the first word; low answers in about 4 s, with scenes as good.
ASSISTANT_REASONING = os.getenv("ASSISTANT_REASONING", "low")

# --- Voice (ElevenLabs speech-to-speech) ----------------------------------
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")
ELEVENLABS_STS_MODEL = os.getenv("ELEVENLABS_STS_MODEL", "eleven_multilingual_sts_v2")

# --- fal.ai models ----------------------------------------------------------
# Model IDs change often. If fal.ai renames one, change it here (or in .env).
# Nano Banana 3 (Google, December 2026): pictures at 2K for about $0.08 (billed by tokens; $0.074-0.086 measured on
# real scenes with 5 reference pictures, 2026-12-11) instead of Nano Banana
# Pro at 1K for $0.15, with better consistency of the face and the product across scenes. 2K keeps the detail of a
# 1080p ad. To go back: FAL_IMAGE_MODEL=fal-ai/nano-banana-pro and FAL_EDIT_MODEL=fal-ai/nano-banana-pro/edit.
FAL_IMAGE_MODEL = os.getenv("FAL_IMAGE_MODEL", "google/nano-banana-3")              # text -> image (actor, place)
FAL_EDIT_MODEL = os.getenv("FAL_EDIT_MODEL", "google/nano-banana-3/edit")           # actor + product photos -> scene image


def _picture_model(model: str) -> dict:
    """What the app knows about a picture model: the size to ask for, its price per picture (USD, for test mode and
    when fal's price can't be read) and its price in credits (≈ price / $0.02, rounded up)."""
    if "nano-banana-3" in model:
        return {"extra": {"resolution": "2K"}, "usd": 0.08, "credits": 4}
    if "nano-banana-pro" in model:
        return {"extra": {"resolution": "1K"}, "usd": 0.15, "credits": 8}
    return {"extra": {}, "usd": 0.039, "credits": 2}          # Nano Banana and others: price per picture
# image + audio (+ acting prompt) -> talking video. OmniHuman v1.5: 1080p, takes lines of any length.
# HeyGen Avatar 6 ("heygen/avatar-6/image-to-video", 1080p, $0.10 a second) was tried (#78): better lips, but the actor
# moved strangely. It can be set here; OmniHuman stays until the pipeline is redone.
# v2 ("bytedance/omnihuman/v2"): about a third cheaper, 720p (scaled to 1080p), lines under 4 s padded.
# The resolution, the shortest line and the fallback price below follow whichever model is set.
FAL_LIPSYNC_MODEL = os.getenv("FAL_LIPSYNC_MODEL", "fal-ai/bytedance/omnihuman/v1.5")
# The shortest voice the lip-sync model takes (v1.5: no minimum; v2: 4 s). A shorter line is sent padded with silence,
# and the clip is cut back to the line's real length when the video is put together.
FAL_LIPSYNC_MIN_SECS = float(os.getenv("FAL_LIPSYNC_MIN_SECS", "4" if "omnihuman/v2" in FAL_LIPSYNC_MODEL else "0"))
# The lips of every talking clip are then redrawn on the seller's voice by a second model (#95): chosen by the user on a
# Derja line, OmniHuman for the acting and Sync 3 for the lips. $8 a minute. FAL_LIPS_MODEL=off: OmniHuman's own lips.
FAL_LIPS_MODEL = os.getenv("FAL_LIPS_MODEL", "fal-ai/sync-lipsync/v3")
if FAL_LIPS_MODEL.lower() in ("", "off", "0", "none"):
    FAL_LIPS_MODEL = ""
FAL_VIDEO_MODEL = os.getenv("FAL_VIDEO_MODEL", "fal-ai/kling-video/v2.5-turbo/pro/image-to-video")  # image -> b-roll
# Standard quality (720p): the cheaper sibling of each clip model. HD (1080p) uses the two models above.
FAL_LIPSYNC_MODEL_STANDARD = os.getenv("FAL_LIPSYNC_MODEL_STANDARD", "bytedance/omnihuman/v2")
# Product shots use the same model in both: only Kling's "pro" films between a first and a last image (#100).
FAL_VIDEO_MODEL_STANDARD = os.getenv("FAL_VIDEO_MODEL_STANDARD", "fal-ai/kling-video/v2.5-turbo/pro/image-to-video")
# The quality a new ad starts with: "hd" or "standard" (QUALITY=standard is handy for tests).
QUALITY = os.getenv("QUALITY", "hd") if os.getenv("QUALITY", "hd") in ("hd", "standard") else "hd"

# Which providers run a model, tried in order (providers without keys are skipped; a model with no route
# runs on fal). JSON in .env: AI_ROUTES={"<model as the app names it>": ["<provider>:<its name there>", ...]}.
# OmniHuman goes to BytePlus first when its keys are set (the same model, cheaper: 1.5 about 25 %, 2.0 about 33 %),
# else to fal. BytePlus's names: docs.byteplus.com, "OmniHuman 1.5 / 2.0 video generation" (req_key).
AI_ROUTES = {
    "fal-ai/bytedance/omnihuman/v1.5": ["byteplus:realman_avatar_picture_omni15_cv", "fal:fal-ai/bytedance/omnihuman/v1.5"],
    "bytedance/omnihuman/v2": ["byteplus:realman_avatar_picture_omni20_cv", "fal:bytedance/omnihuman/v2"],
}

# Extra arguments sent to each model (JSON in .env), e.g. FAL_LIPSYNC_EXTRA={"resolution":"1080p"}
def _json_env(name, default):
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        import logging
        logging.getLogger("choufly.config").warning("%s is not valid JSON, ignoring it", name)
        return default

FAL_IMAGE_EXTRA = _json_env("FAL_IMAGE_EXTRA", {"aspect_ratio": "9:16", "output_format": "jpeg",
                                                **_picture_model(FAL_IMAGE_MODEL)["extra"]})
FAL_EDIT_EXTRA = _json_env("FAL_EDIT_EXTRA", {"aspect_ratio": "9:16", "output_format": "jpeg",
                                              **_picture_model(FAL_EDIT_MODEL)["extra"]})
# Pictures to choose from. The choices that matter are made once per ad: the actor's face and the place
# (every scene picture is then made from them), so each scene gets a single picture by default.
SCENE_IMAGE_OPTIONS = max(1, min(4, int(os.getenv("SCENE_IMAGE_OPTIONS", "1"))))
ACTOR_IMAGE_OPTIONS = max(1, min(4, int(os.getenv("ACTOR_IMAGE_OPTIONS", "3"))))
PLACE_IMAGE_OPTIONS = max(1, min(4, int(os.getenv("PLACE_IMAGE_OPTIONS", "3"))))
# Credits per picture: 4 for Nano Banana 3 at 2K (≈ $0.08), 8 for Nano Banana Pro ($0.15), 2 for Nano Banana.
CREDITS_PER_SCENE_IMAGE = int(os.getenv("CREDITS_PER_SCENE_IMAGE", str(_picture_model(FAL_EDIT_MODEL)["credits"])))
CREDITS_PER_ACTOR_IMAGE = int(os.getenv("CREDITS_PER_ACTOR_IMAGE", str(_picture_model(FAL_IMAGE_MODEL)["credits"])))
# A product shot right after a talking scene starts from that clip's last frame (same moment, light and pose),
# so its picture is made once that video is ready. CHAIN_PRODUCT_SHOTS=0 makes it from scene 1's picture at once.
CHAIN_PRODUCT_SHOTS = os.getenv("CHAIN_PRODUCT_SHOTS", "1") == "1"
FAL_LIPSYNC_EXTRA = _json_env("FAL_LIPSYNC_EXTRA", {} if "omnihuman/v2" in FAL_LIPSYNC_MODEL else {"resolution": "1080p"})
AI_ROUTES = {**AI_ROUTES, **_json_env("AI_ROUTES", {})}
FAL_VIDEO_EXTRA = _json_env("FAL_VIDEO_EXTRA", {"negative_prompt": "blur, distort, low quality, extra fingers, deformed clothes, text, logo"})


def lipsync_prompt(model: str) -> str:
    """The name each talking model gives to our acting direction."""
    return "motion_prompt" if model.startswith("heygen/") else "prompt"


def lipsync_room(model: str) -> int:
    """The longest direction a talking model takes, in characters: HeyGen refuses the whole request past 1200."""
    return 1200 if model.startswith("heygen/") else 2500


def _lip_price(model: str) -> float:
    """What a second of talking video costs (USD)."""
    return 0.105 if "omnihuman/v2" in model else 0.10 if model.startswith("heygen/") else 0.16


def first_image(model: str) -> str:
    """The name a video model gives to its first image, and (last_image) to its last one: "" if it takes none."""
    return "start_image_url" if any(v in model for v in ("/v2.6/", "/v3/")) else "image_url"


def last_image(model: str) -> str:
    if any(v in model for v in ("/v2.6/", "/v3/")):
        return "end_image_url"
    return "tail_image_url" if "/v2.5-turbo/pro/" in model else ""


def _lip_min(model: str) -> float:
    return 4.0 if "omnihuman/v2" in model else 0.0


def _lip_extra(model: str) -> dict:
    return {} if "omnihuman/v2" in model else {"resolution": "1080p"}


# What each quality uses for the clips (pictures are the same in both).
TIERS = {
    "hd": {"lipsync": FAL_LIPSYNC_MODEL, "lipsync_min": FAL_LIPSYNC_MIN_SECS, "lipsync_extra": FAL_LIPSYNC_EXTRA,
           "video": FAL_VIDEO_MODEL},
    "standard": {"lipsync": FAL_LIPSYNC_MODEL_STANDARD, "lipsync_min": _lip_min(FAL_LIPSYNC_MODEL_STANDARD),
                 "lipsync_extra": _lip_extra(FAL_LIPSYNC_MODEL_STANDARD), "video": FAL_VIDEO_MODEL_STANDARD},
}


def tier(quality: str | None) -> dict:
    return TIERS.get(quality or QUALITY, TIERS[QUALITY])


# --- Background jobs (services/background.py) ----------------------------------
# The jobs wait for the providers on one loop; these say how many calls to each run at the same time, all ads
# together. Keep them under what your account allows at each provider (fal and ElevenLabs cap simultaneous
# requests by plan). ffmpeg uses the CPU: by default one per core. JSON in .env, e.g. JOB_LIMITS={"fal": 20}.
LIMITS = {"fal": 10, "byteplus": 5, "elevenlabs": 3, "openrouter": 8, "ffmpeg": os.cpu_count() or 2,
          **_json_env("JOB_LIMITS", {})}
# Helper threads for the short blocking work of the jobs (database, files, Pillow).
JOB_HELPER_THREADS = max(4, int(os.getenv("JOB_HELPER_THREADS", "16")))

# --- Cost estimates (USD) used for the cost log ----------------------------
# Check them against your real bills and adjust.
# --- What each provider charges us (see services/costs.py) -------------------------------------
# fal.ai: the live price comes from fal's pricing API. These are only used if that API can't be
# reached, and in test mode, to show what a step would have cost.
FAL_FALLBACK_PRICES = {
    "fal-ai/sync-lipsync/v3": (8 / 60, "second"),
    FAL_VIDEO_MODEL_STANDARD: (float(os.getenv("COST_VIDEO_STANDARD_PER_SEC", "0.042" if "/standard/" in FAL_VIDEO_MODEL_STANDARD else "0.07")), "second"),
    FAL_LIPSYNC_MODEL_STANDARD: (_lip_price(FAL_LIPSYNC_MODEL_STANDARD), "second"),       # first: the HD model's own price wins
    # pictures: Nano Banana 3 ≈ $0.08 at 2K (billed by tokens: the real cost is read from fal's answer),
    # Nano Banana Pro $0.15 (1K or 2K), Nano Banana $0.039
    FAL_IMAGE_MODEL: (float(os.getenv("COST_IMAGE", str(_picture_model(FAL_IMAGE_MODEL)["usd"]))), "image"),
    FAL_EDIT_MODEL: (float(os.getenv("COST_SCENE_IMAGE", str(_picture_model(FAL_EDIT_MODEL)["usd"]))), "image"),
    FAL_LIPSYNC_MODEL: (float(os.getenv("COST_LIPSYNC_PER_SEC", str(_lip_price(FAL_LIPSYNC_MODEL)))), "second"),
    FAL_VIDEO_MODEL: (float(os.getenv("COST_VIDEO_PER_SEC", "0.07")), "second"),
}
FAL_PRICE_TTL = 6 * 3600          # ask fal for its prices again after 6 hours
# ElevenLabs has no price API: its published Voice Changer rate, the same on every plan.
ELEVENLABS_USD_PER_MIN = float(os.getenv("ELEVENLABS_USD_PER_MIN", "0.12"))
ELEVENLABS_CREDITS_PER_MIN = float(os.getenv("ELEVENLABS_CREDITS_PER_MIN", "1000"))
# The text AI's price per million tokens: used only if OpenRouter doesn't say what a call cost
# (it normally does), and for the estimate in test mode.
LLM_USD_PER_MTOK_IN = float(os.getenv("LLM_USD_PER_MTOK_IN", "2"))
LLM_USD_PER_MTOK_OUT = float(os.getenv("LLM_USD_PER_MTOK_OUT", "10"))
# Dinars: the BCT rate, plus what your bank adds when it pays the providers in dollars.
USD_TO_TND = float(os.getenv("USD_TO_TND", "3.05"))
BANK_FEE_PCT = float(os.getenv("BANK_FEE_PCT", "3"))
USD_TO_TND_PAID = USD_TO_TND * (1 + BANK_FEE_PCT / 100)
# Credits given to every new account (the free trial). Ads made with them carry a watermark.
TRIAL_CREDITS = int(os.getenv("TRIAL_CREDITS", "160"))
# A paid step whose result we could not save is given back at once, this many times a day per account;
# past that it waits for an admin on /admin.
AUTO_REFUNDS_PER_DAY = int(os.getenv("AUTO_REFUNDS_PER_DAY", "3"))
# Who can open the cost page (/admin): comma-separated emails.
ADMIN_EMAILS = {e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()}

# --- Final video -----------------------------------------------------------
# How long we wait for one fal result before telling the person to come back (fal keeps working;
# the next click collects the result without paying again). 1080p talking clips can take minutes.
FAL_WAIT = int(os.getenv("FAL_WAIT", "1500"))
# The ad's size follows its quality: HD 1080 x 1920 (its talking clips are made at 1080p: they used to be shrunk
# to 720p), Standard 720 x 1280 (the size OmniHuman v2 makes, so nothing is blown up).
# VIDEO_SIZE=720 or 1080 forces one size for both.
_FORCED_SIZE = os.getenv("VIDEO_SIZE", "")


def video_size(quality: str | None) -> tuple[int, int]:
    if _FORCED_SIZE in ("720", "1080"):
        return (1080, 1920) if _FORCED_SIZE == "1080" else (720, 1280)
    return (1080, 1920) if quality == "hd" else (720, 1280)


WIDTH, HEIGHT = video_size("standard")     # test-mode placeholders and anything made outside an ad
FPS = 30
# Final video encoding. CRF 17 is visually clean for faces and fabric; "medium" packs it better than "veryfast".
VIDEO_CRF = os.getenv("VIDEO_CRF", "17")
VIDEO_PRESET = os.getenv("VIDEO_PRESET", "medium")
X264 = ["-c:v", "libx264", "-preset", VIDEO_PRESET, "-crf", VIDEO_CRF, "-pix_fmt", "yuv420p", "-profile:v", "high"]
# scenes are encoded once more when joined, so the in-between files are kept near-lossless
X264_WORK = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p"]
# a cross-fade between scenes (seconds). 0 = clean cuts, as real ads are edited; the voice is never cross-faded.
SCENE_FADE = float(os.getenv("SCENE_FADE", "0"))
END_CARD_CTA = os.getenv("END_CARD_CTA", "Commandi tawa")   # used when no scene shows a call to action
# Subtitles burned into the video: off for now (SUBTITLES=1 turns them back on, with the option on the Video step).
SUBTITLES = os.getenv("SUBTITLES", "0") == "1"
# Background music: off for now (MUSIC=1 turns it back on: the ad's own track, else the default one).
MUSIC = os.getenv("MUSIC", "0") == "1"
# Music under every ad that has none of its own: put a track you have the rights to at this path.
DEFAULT_MUSIC = Path(os.getenv("DEFAULT_MUSIC", str(ROOT / "assets" / "music" / "default.mp3")))
MUSIC_VOLUME = float(os.getenv("MUSIC_VOLUME", "0.12"))
# The sound of the place (street, shop, café…) under the voice, so it sounds filmed there. Made once per kind
# of place with ElevenLabs sound effects, then kept in MEDIA_DIR/ambience for every ad.
AMBIENCE_VOLUME = float(os.getenv("AMBIENCE_VOLUME", "0.18"))
# Long pauses inside a recording (hesitations, breaths) are shortened before the voice is converted: they were dead
# air in the ad, the actor stopped talking, and every second was paid twice (ElevenLabs, then the talking clip).
# Pauses longer than VOICE_MAX_PAUSE seconds become VOICE_PAUSE_KEEP seconds. VOICE_MAX_PAUSE=0 turns it off.
VOICE_MAX_PAUSE = float(os.getenv("VOICE_MAX_PAUSE", "0.4"))
VOICE_PAUSE_KEEP = float(os.getenv("VOICE_PAUSE_KEEP", "0.25"))
# The air kept before the first word and after the last one of each recording, and the breath added between two
# lines recorded apart. A join between two lines is air + breath + air (0.06 + 0.12 + 0.06 = about 0.24 s; it was
# 0.44 s, and a 55 s ad had 17 silent gaps). The first line starts the ad after only VOICE_EDGE_AIR.
VOICE_EDGE_AIR = float(os.getenv("VOICE_EDGE_AIR", "0.06"))
VOICE_BLOCK_GAP = float(os.getenv("VOICE_BLOCK_GAP", "0.12"))
# The end card (logo, offer, call to action), in seconds. It has no voice: the place sound or the music plays
# under it when the ad has them, else it is silent, so it stays short.
END_CARD_SECS = float(os.getenv("END_CARD_SECS", "1.0"))
# The sound of each kind of place (ElevenLabs sound effects, made once per kind and kept). v3: v2 is removed on
# 2027-03-01. v3 can't loop by itself, so the app makes the loop seamless (the end fades into the start).
AMBIENCE_MODEL = os.getenv("AMBIENCE_MODEL", "eleven_text_to_sound_v3")
FONT_PATH = os.getenv("FONT_PATH", "")
# The ad's font, kept with the app so the live preview and the final video use the same file (assets/fonts).
AD_FONT = ROOT / "assets" / "fonts" / "DejaVuSans-Bold.ttf"
FONT_CANDIDATES = [
    FONT_PATH,
    str(AD_FONT),
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/tahomabd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
]
