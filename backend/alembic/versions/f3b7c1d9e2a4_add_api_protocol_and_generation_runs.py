"""add api protocol and generation runs

Revision ID: f3b7c1d9e2a4
Revises: dc9e95efa420
Create Date: 2026-12-14 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f3b7c1d9e2a4"
down_revision: str | Sequence[str] | None = "dc9e95efa420"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "llm_profiles",
        sa.Column(
            "api_protocol",
            sa.String(length=30),
            server_default="chat_completions",
            nullable=False,
            comment="API 协议: chat_completions/responses",
        ),
    )

    op.create_table(
        "generation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("user_message_id", sa.Uuid(), nullable=False),
        sa.Column("assistant_message_id", sa.Uuid(), nullable=False),
        sa.Column("llm_profile_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("base_url_snapshot", sa.String(length=500), nullable=False),
        sa.Column("api_protocol", sa.String(length=30), nullable=False),
        sa.Column("config_version", sa.Integer(), nullable=False),
        sa.Column("config_snapshot", sa.JSON(), nullable=False),
        sa.Column("llm_profile_snapshot", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("error_code", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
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
            ["assistant_message_id"],
            ["messages.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["llm_profile_id"],
            ["llm_profiles.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_message_id"],
            ["messages.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "assistant_message_id",
            name="uq_generation_runs_assistant_message_id",
        ),
    )
    op.create_index(
        "ix_generation_runs_conversation_id",
        "generation_runs",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        "ix_generation_runs_conversation_status",
        "generation_runs",
        ["conversation_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_generation_runs_conversation_status",
        table_name="generation_runs",
    )
    op.drop_index(
        "ix_generation_runs_conversation_id",
        table_name="generation_runs",
    )
    op.drop_table("generation_runs")
    op.drop_column("llm_profiles", "api_protocol")
