from datetime import datetime

from sqlalchemy import DateTime, func, Boolean
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """所有 SQLAlchemy 模型的基类。

    下一步在 app/models/ 中创建模型，并让它们继承 Base。
    """

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    # deleted_flag: Mapped[bool] = mapped_column(Boolean, server_default="false")
