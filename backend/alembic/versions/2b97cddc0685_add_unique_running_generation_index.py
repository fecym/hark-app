"""add unique running generation index

Revision ID: 2b97cddc0685
Revises: a9d4e2c7b1f3
Create Date: 2026-12-15 20:29:19.219745

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '2b97cddc0685'
down_revision: str | Sequence[str] | None = 'a9d4e2c7b1f3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "uq_generation_runs_one_running_per_conversation"
RUNNING_WHERE = sa.text("status = 'running'")


def _supports_partial_index() -> bool:
    """PostgreSQL/SQLite 支持 WHERE 部分索引；MySQL 不支持。"""
    return op.get_bind().dialect.name in {"postgresql", "sqlite"}


def upgrade() -> None:
    """同一会话最多只能存在一个 running 的 GenerationRun。"""
    if not _supports_partial_index():
        # MySQL 没有 partial index；保留应用层检查，不能创建普通唯一索引，
        # 否则同一会话的历史 succeeded/failed 记录也会互相冲突。
        return

    op.create_index(
        INDEX_NAME,
        "generation_runs",
        ["conversation_id"],
        unique=True,
        postgresql_where=RUNNING_WHERE,
        sqlite_where=RUNNING_WHERE,
    )


def downgrade() -> None:
    if not _supports_partial_index():
        return
    op.drop_index(INDEX_NAME, table_name="generation_runs")
