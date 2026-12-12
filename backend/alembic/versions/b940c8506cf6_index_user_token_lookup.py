"""index user token lookup

Revision ID: b940c8506cf6
Revises: d99226e45c20
Create Date: 2026-12-12 11:48:27.283238

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b940c8506cf6'
down_revision: str | Sequence[str] | None = 'd99226e45c20'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # batch_alter_table 同时兼容 MySQL 和 SQLite 的字段变更。
    with op.batch_alter_table('user_tokens') as batch_op:
        batch_op.alter_column(
            'token',
            existing_type=sa.String(length=1024),
            type_=sa.String(length=512),
            existing_nullable=False,
        )
        batch_op.create_index(
            'ix_user_tokens_token',
            ['token'],
            unique=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('user_tokens') as batch_op:
        batch_op.drop_index('ix_user_tokens_token')
        batch_op.alter_column(
            'token',
            existing_type=sa.String(length=512),
            type_=sa.String(length=1024),
            existing_nullable=False,
        )
