from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.db.types import UTCDateTime
from app.utils.time import utc_now


class Base(DeclarativeBase):
    """所有 SQLAlchemy 模型的基类。

    created_at / updated_at 统一使用 UTC，并由 SQLAlchemy 自动维护：
    - 插入时：default=utc_now；
    - 更新时：onupdate=utc_now；
    - 数据库默认值 server_default=func.now() 仅作为原始 SQL 插入时的兜底。

    业务 Service 不应再手动给这两个通用字段赋值，只对领域事件时间
    （started_at、finished_at、last_message_at、deleted_at 等）显式赋值。
    """

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        default=utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        default=utc_now,
        server_default=func.now(),
        onupdate=utc_now,
    )
