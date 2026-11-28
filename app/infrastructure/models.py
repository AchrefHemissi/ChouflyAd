"""Database tables.

users     one row per account, with when they accepted the terms and confirmed voice consent
projects  one row per ad: owner, name, timestamps, and `state` (the ad's full progress as JSON:
          script lines, scenes, statuses, media paths). `version` goes up on every save.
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
    provider: Mapped[str] = mapped_column(String(20))                   # fal, elevenlabs, anthropic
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
