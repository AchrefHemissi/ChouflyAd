"""Names and tags for actors and places, so the pictures mean something and can be filtered.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-29
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("actors") as b:
        b.add_column(sa.Column("name", sa.String(80), nullable=False, server_default=""))
        b.add_column(sa.Column("tags", sa.String(300), nullable=False, server_default=""))
        b.add_column(sa.Column("gender", sa.String(10), nullable=False, server_default=""))
    with op.batch_alter_table("places") as b:
        b.add_column(sa.Column("name", sa.String(80), nullable=False, server_default=""))
        b.add_column(sa.Column("tags", sa.String(300), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("places") as b:
        b.drop_column("tags")
        b.drop_column("name")
    with op.batch_alter_table("actors") as b:
        b.drop_column("gender")
        b.drop_column("tags")
        b.drop_column("name")
