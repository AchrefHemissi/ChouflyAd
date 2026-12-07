"""Consent: when the user accepted the terms and confirmed voice consent.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("terms_accepted_at", sa.Float(), nullable=True))
        b.add_column(sa.Column("voice_consent_at", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.drop_column("voice_consent_at")
        b.drop_column("terms_accepted_at")
