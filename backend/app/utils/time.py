"""项目时间工具。

当前数据库存在两类时间列：
- 大部分历史表的 created_at / updated_at 是 TIMESTAMP WITHOUT TIME ZONE；
- conversation.last_message_at、title_generated_at、generation_run.started_at / finished_at
  是 TIMESTAMP WITH TIME ZONE。

PostgreSQL asyncpg 会拒绝把带时区的 datetime 直接写入 WITHOUT TIME ZONE 列。
因此业务代码必须显式区分，不能直接混用 datetime.now(UTC)。

规则：
- 写入无时区列：使用 utc_now_naive()；
- 写入带时区列：使用 utc_now()。
"""

from datetime import UTC, datetime


def utc_now() -> datetime:
    """返回带 UTC 时区的当前时间，用于 TIMESTAMPTZ 列。"""
    return datetime.now(UTC)


def utc_now_naive() -> datetime:
    """返回 UTC 时间但移除 tzinfo，用于 TIMESTAMP WITHOUT TIME ZONE 列。"""
    return datetime.now(UTC).replace(tzinfo=None)
