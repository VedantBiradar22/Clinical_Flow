"""Add shared request counters for authentication and AI endpoints.

Revision ID: d47c81e29a10
Revises: c31b70a44d61
"""
from alembic import op
import sqlalchemy as sa

revision = "d47c81e29a10"
down_revision = "c31b70a44d61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "request_limits",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window_start", sa.BigInteger(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    op.create_index("ix_request_limits_window_start", "request_limits", ["window_start"])


def downgrade() -> None:
    op.drop_index("ix_request_limits_window_start", table_name="request_limits")
    op.drop_table("request_limits")
