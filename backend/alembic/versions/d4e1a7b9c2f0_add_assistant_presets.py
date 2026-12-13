"""add assistant presets

Revision ID: d4e1a7b9c2f0
Revises: bfe67f2db196
Create Date: 2026-12-13 11:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d4e1a7b9c2f0"
down_revision: str | Sequence[str] | None = "bfe67f2db196"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assistant_presets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "key",
            sa.String(length=30),
            nullable=False,
            comment="listen/pick/night/translate/spark",
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("greeting", sa.Text(), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("default_ai_name", sa.String(length=20), nullable=False),
        sa.Column("default_user_name", sa.String(length=20), nullable=False),
        sa.Column("default_tone_key", sa.String(length=50), nullable=True),
        sa.Column("default_tone_text", sa.Text(), nullable=True),
        sa.Column("default_max_reply_len", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_assistant_presets_key"),
    )
    op.create_index(
        "ix_assistant_presets_active_sort",
        "assistant_presets",
        ["is_active", "sort_order"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_assistant_presets_active_sort",
        table_name="assistant_presets",
    )
    op.drop_table("assistant_presets")
