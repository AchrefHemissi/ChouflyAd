"""When the password was last changed: logs out the other devices, and makes a reset link work only once (#21).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-11
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("password_changed_at", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.drop_column("password_changed_at")
