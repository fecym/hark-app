"""add game tables

Revision ID: 5cb4cee60c9e
Revises: 2fa6449ec61a
Create Date: 2026-12-15 21:05:16.111846

新增第一版小游戏所需的三张表，并让 messages 可以关联游戏局和游戏轮次：

- game_prompts：固定题库；
- game_sessions：一个会话中的一局游戏和计分状态；
- game_rounds：一局游戏中的每一道题，保存题目/答案/提示快照；
- messages.game_session_id / game_round_id：让游戏消息进入统一消息时间线。

messages.kind 在数据库中是 VARCHAR，不是 PostgreSQL 原生 ENUM，
所以增加 gameQuestion/gameAnswer/gameHint/gameResult/gameSummary 不需要改列类型。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "5cb4cee60c9e"
down_revision: str | Sequence[str] | None = "2fa6449ec61a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建小游戏题库、游戏局、轮次，并扩展消息关联字段。"""
    op.create_table(
        "game_prompts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "key",
            sa.String(length=50),
            nullable=False,
            comment="稳定的种子数据 key，例如 riddle_001",
        ),
        sa.Column(
            "game_type",
            sa.Enum(
                "riddle",
                "idiom",
                "poemNext",
                "poemChain",
                "brain",
                name="ck_game_type",
                native_enum=False,
                length=30,
            ),
            nullable=False,
            comment="riddle/idiom/poemNext/poemChain/brain",
        ),
        sa.Column("difficulty", sa.Integer(), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("answer_aliases", sa.JSON(), nullable=True),
        sa.Column("hint_text", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_index(
        "ix_game_prompts_type_active_sort",
        "game_prompts",
        ["game_type", "is_active", "sort_order"],
        unique=False,
    )

    op.create_table(
        "game_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "game_type",
            sa.Enum(
                "riddle",
                "idiom",
                "poemNext",
                "poemChain",
                "brain",
                name="ck_game_type",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "completed",
                "abandoned",
                name="ck_game_sessions_status",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            comment="active/completed/abandoned",
        ),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("total_rounds", sa.Integer(), nullable=False),
        sa.Column("streak", sa.Integer(), nullable=False),
        sa.Column("max_streak", sa.Integer(), nullable=False),
        sa.Column("current_round_no", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_game_sessions_conversation_status",
        "game_sessions",
        ["conversation_id", "status"],
        unique=False,
    )
    # 同一会话最多只能有一个 active 游戏。
    # 这是数据库层兜底：即使两个请求同时通过业务检查，也只有一个能插入成功。
    op.create_index(
        "uq_game_sessions_one_active_per_conversation",
        "game_sessions",
        ["conversation_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
        sqlite_where=sa.text("status = 'active'"),
    )

    op.create_table(
        "game_rounds",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("game_session_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("round_no", sa.Integer(), nullable=False),
        sa.Column("prompt_id", sa.Uuid(), nullable=True),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("answer_aliases", sa.JSON(), nullable=True),
        sa.Column("hint_text", sa.Text(), nullable=True),
        sa.Column("user_answer", sa.Text(), nullable=True),
        sa.Column(
            "client_message_id",
            sa.String(length=64),
            nullable=True,
            comment="一次答题提交的幂等 ID",
        ),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "asking",
                "answered",
                "skipped",
                name="ck_game_rounds_status",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            comment="asking/answered/skipped",
        ),
        sa.Column("hint_used", sa.Boolean(), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["game_session_id"],
            ["game_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prompt_id"],
            ["game_prompts.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "game_session_id",
            "client_message_id",
            name="uq_game_rounds_session_client_message_id",
        ),
        sa.UniqueConstraint(
            "game_session_id",
            "round_no",
            name="uq_game_rounds_session_round_no",
        ),
    )
    op.create_index(
        "ix_game_rounds_session_status",
        "game_rounds",
        ["game_session_id", "status"],
        unique=False,
    )

    # SQLite 不支持直接 ALTER TABLE ADD CONSTRAINT，batch_alter_table 会在
    # SQLite 上自动重建表；在 PostgreSQL 上仍然生成普通的 ALTER TABLE。
    with op.batch_alter_table("messages", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "game_session_id",
                sa.Uuid(),
                nullable=True,
                comment="所属游戏局",
            )
        )
        batch_op.add_column(
            sa.Column(
                "game_round_id",
                sa.Uuid(),
                nullable=True,
                comment="所属游戏轮次",
            )
        )
        batch_op.create_index(
            batch_op.f("ix_messages_game_session_id"),
            ["game_session_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_messages_game_round_id"),
            ["game_round_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_messages_game_session_id_game_sessions",
            "game_sessions",
            ["game_session_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_messages_game_round_id_game_rounds",
            "game_rounds",
            ["game_round_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    """回滚小游戏表和 messages 上的关联字段。"""
    with op.batch_alter_table("messages", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_messages_game_round_id_game_rounds",
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            "fk_messages_game_session_id_game_sessions",
            type_="foreignkey",
        )
        batch_op.drop_index(batch_op.f("ix_messages_game_round_id"))
        batch_op.drop_index(batch_op.f("ix_messages_game_session_id"))
        batch_op.drop_column("game_round_id")
        batch_op.drop_column("game_session_id")

    op.drop_index(
        "ix_game_rounds_session_status",
        table_name="game_rounds",
    )
    op.drop_table("game_rounds")

    op.drop_index(
        "uq_game_sessions_one_active_per_conversation",
        table_name="game_sessions",
        postgresql_where=sa.text("status = 'active'"),
        sqlite_where=sa.text("status = 'active'"),
    )
    op.drop_index(
        "ix_game_sessions_conversation_status",
        table_name="game_sessions",
    )
    op.drop_table("game_sessions")

    op.drop_index(
        "ix_game_prompts_type_active_sort",
        table_name="game_prompts",
    )
    op.drop_table("game_prompts")
