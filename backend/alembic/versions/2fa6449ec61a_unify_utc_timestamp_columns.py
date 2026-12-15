"""unify utc timestamp columns

Revision ID: 2fa6449ec61a
Revises: 2b97cddc0685
Create Date: 2026-12-15 20:45:00.000000

把所有通用 created_at / updated_at 从 TIMESTAMP WITHOUT TIME ZONE
统一迁移为 TIMESTAMP WITH TIME ZONE（PostgreSQL），应用层通过 UTCDateTime
统一按 UTC 读写。已有 naive 时间按 UTC 解释。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2fa6449ec61a"
down_revision: str | Sequence[str] | None = "2b97cddc0685"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 只迁移通用审计时间列。
# user_tokens.created_at / expires_at 以及 conversations、generation_runs 的
# 业务事件时间原本已经是 timezone=True，不在这里重复修改。
NAIVE_AUDIT_COLUMNS: dict[str, tuple[str, ...]] = {
    "users": ("created_at", "updated_at"),
    "user_tokens": ("updated_at",),
    "assistant_presets": ("created_at", "updated_at"),
    "tone_templates": ("created_at", "updated_at"),
    "llm_profiles": ("created_at", "updated_at"),
    "conversations": ("created_at", "updated_at"),
    "ai_configs": ("created_at", "updated_at"),
    "messages": ("created_at", "updated_at"),
    "generation_runs": ("created_at", "updated_at"),
}


def _alter_audit_columns(*, to_timezone_aware: bool) -> None:
    """按方向统一修改所有通用审计时间列。

    PostgreSQL 的 USING 规则：
    - naive -> timestamptz：按 UTC 解释旧值，避免误按数据库会话时区偏移；
    - timestamptz -> naive：按 UTC 取出墙上时间，保持可回滚。
    SQLite/MySQL 不传 PostgreSQL 专用的 USING 选项。
    """
    dialect_name = op.get_bind().dialect.name

    for table_name, columns in NAIVE_AUDIT_COLUMNS.items():
        with op.batch_alter_table(table_name) as batch_op:
            for column_name in columns:
                options: dict = {
                    "existing_type": (
                        sa.DateTime()
                        if to_timezone_aware
                        else sa.DateTime(timezone=True)
                    ),
                    "type_": (
                        sa.DateTime(timezone=True)
                        if to_timezone_aware
                        else sa.DateTime()
                    ),
                    "server_default": sa.func.now(),
                }
                if dialect_name == "postgresql":
                    options["postgresql_using"] = (
                        f"{column_name} AT TIME ZONE 'UTC'"
                    )
                batch_op.alter_column(column_name, **options)


def upgrade() -> None:
    _alter_audit_columns(to_timezone_aware=True)


def downgrade() -> None:
    _alter_audit_columns(to_timezone_aware=False)
