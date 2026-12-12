# | 字段                  | 类型           | 说明                                      |
# |-----------------------|----------------|-------------------------------------------|
# | id                    | uuid pk        | 助手 ID                                   |
# | key                   | varchar unique | listen / pick / night / translate / spark |
# | name                  | varchar(50)    | 展示名                                    |
# | description           | varchar(200)   | 选择卡片描述                              |
# | greeting              | text           | 默认问候                                  |
# | system_prompt         | text           | 角色提示词                                |
# | default_tone_key      | varchar        | 默认语气                                  |
# | default_max_reply_len | int            | 默认字数                                  |
# | version               | int            | prompt 版本                               |
# | is_active             | boolean        | 是否上架                                  |
# | sort_order            | int            | 排序                                      |
from datetime import datetime
from uuid import uuid4, UUID

from sqlalchemy import String, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Conversation(Base):
  __tablename__ = "conversations"
  id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
  key: Mapped[str] = mapped_column(unique=True)
  name: Mapped[str] = mapped_column(String(50))
  description: Mapped[str] = mapped_column(String(200))
  greeting: Mapped[str] = mapped_column(String(200))
  system_prompt: Mapped[str] = mapped_column(String(200))
  default_tone_key: Mapped[str] = mapped_column(String(50))
  default_max_reply_len: Mapped[int] = mapped_column(default=1000)
  version: Mapped[int] = mapped_column(default=1)
  is_active: Mapped[bool] = mapped_column(default=True)
  sort_order: Mapped[int] = mapped_column(default=0)

  created_by: Mapped[str] = mapped_column(String(50))

  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default=func.now()
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default=func.now(),
    onupdate=func.now()
  )
