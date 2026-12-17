"""Request bodies, validated by FastAPI. Error codes (not sentences) so the UI can translate them."""
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from ..infrastructure import config

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupIn(BaseModel):
    name: str = Field("", max_length=80)
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=200)
    accept_terms: bool = Field(False, validate_default=True)

    @field_validator("accept_terms")
    @classmethod
    def _terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("terms_required")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("bad_email")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("weak_password")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return v.strip()


class LoginIn(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class ForgotPasswordIn(BaseModel):
    email: str = Field(..., max_length=254)
    lang: Literal["fr", "en", "ar"] = "fr"          # the email is written in the language the page was in

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("bad_email")
        return v


class ResetPasswordIn(BaseModel):
    token: str = Field(..., min_length=1, max_length=1000)
    password: str = Field(..., max_length=200)

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("weak_password")
        return v


class ConsentIn(BaseModel):
    kind: Literal["terms", "voice"]


class DeleteAccountIn(BaseModel):
    password: str = Field(..., max_length=200)


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, max_length=120)
    brand: str | None = Field(None, max_length=120)
    info: str | None = Field(None, max_length=config.MAX_ABOUT_CHARS)   # what the ad is for (#77)
    voice_id: str | None = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]*$")   # an ElevenLabs voice id: goes into a URL path
    captions: bool | None = None
    end_card: bool | None = None
    format: Literal["auto", "try_on", "review", "unboxing", "offer"] | None = None
    ambience: bool | None = None
    brand_id: int | None = Field(None, ge=0)      # one of the account's brands (0: none)
    place_skip: bool | None = None                # went on without choosing a place
    quality: Literal["hd", "standard"] | None = None   # the clips: HD 1080p or Standard 720p
    length: Literal[15, 30, 60] | None = None           # how long the ad should be, in seconds (the chat plans for it)
    speech_lang: Literal["derja", "french", "arabic", "english"] | None = None   # the language the ad is spoken in
    story: str | None = Field(None, max_length=2000)   # the ad's story (#50): a few sentences, the AI's or the seller's


class LineIn(BaseModel):
    text: str = Field(..., max_length=config.MAX_WORDS_CHARS)


class SceneIn(BaseModel):
    id: str | None = Field(None, max_length=12)      # the scene's id (decision 009): it keeps what was made for it
    type: Literal["talking", "broll"]
    line: int | None = None
    image_prompt: str = Field("", max_length=2000)
    motion_prompt: str = Field("", max_length=config.MAX_SCENARIO_CHARS)     # the scenario
    overlay: str = Field("", max_length=120)
    duration: float = Field(3, ge=1, le=10)
    # from the AI scenario (all optional, all editable): what the block means in English, its tone,
    # its framing, and the word the on-screen label appears on
    meaning: str = Field("", max_length=500)
    emotion: str = Field("", max_length=60)
    shot: Literal["", "medium", "full", "close"] = ""
    cue: str = Field("", max_length=60)
    camera: str = Field("", max_length=40)        # the camera move (static, slow orbit…)
    setting: str = Field("", max_length=300)      # where in the place the scene happens
    subtitles: bool = True                        # the scenario turns them off where the screen should stay clean
    place: int | None = Field(None, ge=0)         # which of the ad's places (None: the first one)
    note: str = Field("", max_length=config.MAX_NOTE_CHARS)         # what the forms don't say (from the chat); the prompts follow it


class ActorIn(BaseModel):
    description: str | None = Field(None, max_length=1000)


class PlaceIn(BaseModel):
    description: str | None = Field(None, max_length=300)


class ScenePlaceIn(BaseModel):
    place: int | None = Field(None, ge=0)


class UsePlaceIn(BaseModel):
    place_id: int


class SceneLibPlaceIn(BaseModel):
    place_id: int


class UseActorIn(BaseModel):
    actor_id: int


class SceneActorIn(BaseModel):
    actor_id: int
    every: bool = False                            # this actor for every scene


class TextIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=config.MAX_PASTE_CHARS)
    size: Literal["short", "long"] = "short"


class SheetIn(BaseModel):
    wardrobe: str = Field("", max_length=300)
    place: str = Field("", max_length=300)
    light: str = Field("", max_length=300)
    ambience: str = Field("", max_length=20)         # street, shop, cafe… ("" = street, "none" = no sound)


class CastIn(BaseModel):
    """The seller's answer to "your actors and places, or new ones?" (#80): ids of their saved ones, or "new"."""
    actors: list[int] | Literal["new"] | None = Field(None, max_length=12)
    places: list[int] | Literal["new"] | None = Field(None, max_length=12)


class AskIn(BaseModel):
    """A message to the assistant (#54): it can be about any scene, or the whole ad."""
    message: str = Field(..., min_length=1, max_length=config.MAX_CHAT_CHARS)
    lang: Literal["fr", "en", "ar"] = "fr"
    cast: CastIn | None = None


class ScriptIn(BaseModel):
    actor_prompt: str = Field("", max_length=2000)
    story: str | None = Field(None, max_length=600)       # the ad's story (from the plan); None keeps it
    sheet: SheetIn = Field(default_factory=SheetIn)       # the ad's character and place sheet (from the AI scenario)
    lines: list[LineIn] = Field(..., max_length=config.MAX_SCENES)
    scenes: list[SceneIn] = Field(..., max_length=config.MAX_SCENES)
