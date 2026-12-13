"""add tone templates

Revision ID: e5f2b8c0d3a1
Revises: d4e1a7b9c2f0
Create Date: 2026-12-13 11:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e5f2b8c0d3a1"
down_revision: str | Sequence[str] | None = "d4e1a7b9c2f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tone_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "owner_user_id",
            sa.Uuid(),
            nullable=True,
            comment="NULL 表示内置模板",
        ),
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=12), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_tone_templates_key"),
        sa.UniqueConstraint(
            "owner_user_id",
            "name",
            name="uq_tone_templates_owner_name",
        ),
    )
    op.create_index(
        "ix_tone_templates_owner_active",
        "tone_templates",
        ["owner_user_id", "is_active"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_tone_templates_owner_active",
        table_name="tone_templates",
    )
    op.drop_table("tone_templates")
