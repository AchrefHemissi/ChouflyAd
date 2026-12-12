"""How an actor looks, in one English sentence: the "Character" line of the prompts for actors made from a photo
(written with their name, #49).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-12
"""
import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("actors") as b:
        b.add_column(sa.Column("description", sa.String(300), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("actors") as b:
        b.drop_column("description")
