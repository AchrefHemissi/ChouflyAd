"""Database tables.

users     one row per account, with when they accepted the terms and confirmed voice consent
projects  one row per ad: owner, name, timestamps, and `state` (the ad's full progress as JSON:
          script lines, scenes, statuses, media paths). `version` goes up on every save.
credit_grants  credits a user received: a pack bought, the trial, or a gift. `left` goes down as
          they are spent; a grant stops counting after `expires_at`.
credit_holds   credits set aside for one step while it runs: taken (captured) if it succeeds, given
          back (released) if it fails. `split` says which grants they came from.
places    an account's places: an empty location picture made once and reused in any ad (every scene is made there).
brands    an account's brands: a name, a short description (what it sells, its tone) and a logo, reused in
          every ad of that brand (the scenario reads the description, the end card shows the logo).
actors    the actor library: faces made once and reused in any ad for free. `shared` ones (the default actor)
          are offered to everyone; the others belong to the account that made them.
usage_events  one row per call to a paid AI provider: who it was for, what it produced and what it
          cost us. Kept when the ad or the account is deleted (the money was spent); the user link
          then becomes empty.
"""
import time

from sqlalchemy import JSON, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

# JSONB on PostgreSQL (indexable, compact), plain JSON on SQLite.
JSONType = JSON().with_variant(JSONB(), "postgresql")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[float] = mapped_column(Float, default=time.time)
    # Consent timestamps (None = not given yet)
    terms_accepted_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    voice_consent_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    # When the password was last changed (None: never). The login cookie remembers it, so changing the password
    # logs out the other devices; a reset link carries it, so the link works only once.
    password_changed_at: Mapped[float | None] = mapped_column(Float, nullable=True)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    state: Mapped[dict] = mapped_column(JSONType)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)
    updated_at: Mapped[float] = mapped_column(Float, default=time.time, index=True)


class UsageEvent(Base):
    __tablename__ = "usage_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[float] = mapped_column(Float, default=time.time, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    ad_id: Mapped[str] = mapped_column(String(40), index=True)          # no foreign key: kept after the ad is deleted
    ad_name: Mapped[str] = mapped_column(String(120), default="")
    step: Mapped[str] = mapped_column(String(60))                       # "scene clip 2", "voice line 1"…
    provider: Mapped[str] = mapped_column(String(20))                   # fal, elevenlabs, openrouter
    model: Mapped[str] = mapped_column(String(120), default="")
    request_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)  # the provider's id
    quantity: Mapped[float] = mapped_column(Float)                      # units the provider bills
    unit: Mapped[str] = mapped_column(String(20))                       # image, second, token…
    unit_price_usd: Mapped[float] = mapped_column(Float)
    cost_usd: Mapped[float] = mapped_column(Float)                      # quantity × unit price, at the time
    status: Mapped[str] = mapped_column(String(12), default="measured")  # measured, confirmed, test
    confirmed_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)  # the provider's own figure
    confirmed_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    detail: Mapped[dict] = mapped_column(JSONType, default=dict)        # tokens in/out, credits, price source…


class CreditGrant(Base):
    __tablename__ = "credit_grants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pack: Mapped[str] = mapped_column(String(20))                # essai, starter, pro, agence, gift
    source: Mapped[str] = mapped_column(String(20))              # signup, purchase, admin
    credits: Mapped[int] = mapped_column(Integer)
    left: Mapped[int] = mapped_column(Integer)
    price_tnd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)
    expires_at: Mapped[float] = mapped_column(Float, index=True)
    note: Mapped[str] = mapped_column(String(200), default="")


class CreditHold(Base):
    __tablename__ = "credit_holds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    ad_id: Mapped[str] = mapped_column(String(40), index=True)
    step: Mapped[str] = mapped_column(String(60))
    credits: Mapped[int] = mapped_column(Integer)
    # held, captured, released; unsaved: paid but the result could not be saved (waits for an admin);
    # refunded: such a step given back after it was paid
    status: Mapped[str] = mapped_column(String(10), index=True)
    split: Mapped[list] = mapped_column(JSONType)                # [{"grant": id, "n": credits}, …]
    trial: Mapped[int] = mapped_column(Integer, default=0)        # credits taken from the trial pack
    created_at: Mapped[float] = mapped_column(Float, default=time.time)
    settled_at: Mapped[float | None] = mapped_column(Float, nullable=True)


class Actor(Base):
    __tablename__ = "actors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True)
    shared: Mapped[int] = mapped_column(Integer, default=0, index=True)    # 1: offered to every account
    prompt: Mapped[str] = mapped_column(String(1000), default="")
    file: Mapped[str] = mapped_column(String(200))                         # under MEDIA_DIR/actors
    name: Mapped[str] = mapped_column(String(80), default="")              # "Amine": shown to the person
    tags: Mapped[str] = mapped_column(String(300), default="")             # "about 30, casual, smiling"
    gender: Mapped[str] = mapped_column(String(10), default="")            # "man" / "woman" (for the filters)
    description: Mapped[str] = mapped_column(String(300), default="")      # how they look, in English (prompts)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(1000), default="")
    logo: Mapped[str] = mapped_column(String(200), default="")              # under MEDIA_DIR/brands ("" = none)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)


class Place(Base):
    __tablename__ = "places"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(String(300), default="")
    file: Mapped[str] = mapped_column(String(200))                          # under MEDIA_DIR/places
    name: Mapped[str] = mapped_column(String(80), default="")               # "La Marsa street"
    tags: Mapped[str] = mapped_column(String(300), default="")              # "outdoor, street, sunny"
    seen: Mapped[str] = mapped_column(String(600), default="")              # what its picture shows (prompts)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)
