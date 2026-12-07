"""Actor library: faces made once and reused in any ad.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-29
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "actors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("shared", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("prompt", sa.String(1000), nullable=False, server_default=""),
        sa.Column("file", sa.String(200), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_actors_owner_id", "actors", ["owner_id"])
    op.create_index("ix_actors_shared", "actors", ["shared"])


def downgrade() -> None:
    op.drop_index("ix_actors_shared", table_name="actors")
    op.drop_index("ix_actors_owner_id", table_name="actors")
    op.drop_table("actors")
