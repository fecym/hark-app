"""make temperature optional

Revision ID: a9d4e2c7b1f3
Revises: f3b7c1d9e2a4
Create Date: 2026-12-14 21:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9d4e2c7b1f3"
down_revision: str | Sequence[str] | None = "f3b7c1d9e2a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 部分推理模型不接受 temperature，NULL 表示请求中不发送该字段。
    op.alter_column(
        "llm_profiles",
        "temperature",
        existing_type=sa.Float(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute("UPDATE llm_profiles SET temperature = 0.7 WHERE temperature IS NULL")
    op.alter_column(
        "llm_profiles",
        "temperature",
        existing_type=sa.Float(),
        nullable=False,
    )
