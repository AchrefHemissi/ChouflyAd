"""What a library place's picture shows, in English, written once by the AI from the picture (#84): the seller's
own name for a place is often vague, and the prompts would guess.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-16
"""
import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("places") as b:
        b.add_column(sa.Column("seen", sa.String(600), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("places") as b:
        b.drop_column("seen")
