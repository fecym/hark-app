"""跨数据库统一的 UTC 时间列类型。

目标：
- Python 业务代码永远只认识带 UTC 时区的 datetime；
- PostgreSQL 使用真正的 TIMESTAMPTZ；
- SQLite / MySQL 的 DATETIME 不保存时区时，由本类型统一做转换：
  写入前转成 UTC 并去掉 tzinfo，读取后再补回 UTC tzinfo。

这样业务 Service 不需要再区分“当前数据库是什么类型”或手动维护 naive/aware。
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator):
    """统一读写 UTC 时间的 SQLAlchemy 类型。"""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        """写入数据库前规范化为 UTC。

        - PostgreSQL：保留 aware UTC，直接交给 TIMESTAMPTZ；
        - SQLite/MySQL：DATETIME 不保留时区，写入去掉 tzinfo 的 UTC 时间；
        - 如果调用方传了 naive datetime，统一按 UTC 解释，而不是按服务器本地时区解释。
        """
        if value is None:
            return None

        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        value = value.astimezone(UTC)

        if dialect.name in {"sqlite", "mysql"}:
            return value.replace(tzinfo=None)
        return value

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        """从数据库读取后统一表现为带 UTC 时区的 datetime。"""
        if value is None:
            return None

        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
