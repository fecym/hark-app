"""项目统一时间工具。

项目统一约定：
- 所有业务时间使用 UTC；
- Python 代码统一调用 utc_now()；
- 数据库模型统一使用 UTCDateTime；
- 前端按用户本地时区展示。

不再提供 utc_now_naive()：SQLite/MySQL 的无时区差异由 UTCDateTime 统一处理。
"""

from datetime import UTC, datetime


def utc_now() -> datetime:
    """返回带 UTC 时区的当前时间。"""
    return datetime.now(UTC)
