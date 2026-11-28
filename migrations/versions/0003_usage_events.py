"""Usage ledger: one row per call to a paid AI provider, with what it cost us.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "usage_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("ad_id", sa.String(40), nullable=False),
        sa.Column("ad_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("step", sa.String(60), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(120), nullable=False, server_default=""),
        sa.Column("request_id", sa.String(80), nullable=True),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("unit_price_usd", sa.Float(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="measured"),
        sa.Column("confirmed_cost_usd", sa.Float(), nullable=True),
        sa.Column("confirmed_at", sa.Float(), nullable=True),
        sa.Column("detail", JSONType, nullable=False),
    )
    for col in ("created_at", "user_id", "ad_id", "request_id"):
        op.create_index(f"ix_usage_events_{col}", "usage_events", [col])


def downgrade() -> None:
    op.drop_table("usage_events")
