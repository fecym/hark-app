# | 字段                | 类型         | 约束                              | 说明                    |
# | ------------------- | ------------ | --------------------------------- | ----------------------- |
# | id                  | UUID         | PK                                | 会话 ID                 |
# | user_id             | UUID         | FK users.id, not null             | 所属用户                |
# | assistant_preset_id | UUID         | FK assistant_presets.id, not null | 来源助手预设            |
# | title               | varchar(100) | not null                          | 会话标题                |
# | status              | varchar(20)  | not null                          | active/archived/deleted |
# | last_message_at     | datetime     | nullable                          | 列表排序                |
# | created_at          | datetime     | not null                          | 创建时间                |
# | updated_at          | datetime     | not null                          | 更新时间                |
# | deleted_at          | datetime     | nullable                          | 软删除时间              |
# | archived_at         | datetime     | nullable                          | 归档时间                |
from datetime import datetime
from uuid import uuid4, UUID

from sqlalchemy import String, DateTime, func, ForeignKey, ForeignKeyConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False, comment="所属用户")
    assistant_preset_id: Mapped[UUID] = mapped_column(ForeignKey("assistant_presets.id"), nullable=False,
                                                      comment="来源助手预设", index=True)
    title: Mapped[str] = mapped_column(String(100), nullable=True, comment="会话标题")
    status: Mapped[str] = mapped_column(String(20), nullable=False, comment="会话状态: active/archived/deleted",
                                        default="active")

    title_source: Mapped[str] = mapped_column(String(20), nullable=False, comment="标题来源: user/auto/default", default="default")
    title_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="标题生成时间")

    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, comment="列表排序")
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, comment="软删除时间")
    archived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, comment="归档时间")

    __table_args__ = (

        Index(
            "idx_conversations_user_id_status_last_message_at",
            "user_id",
            "status",
            # 用 text() 实现降序索引，不直接写 desc = True
            text("last_message_at DESC")
        ),
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, user_id={self.user_id}, assistant_preset_id={self.assistant_preset_id}, title={self.title}, status={self.status}, last_message_at={self.last_message_at}, deleted_at={self.deleted_at}, archived_at={self.archived_at})>"
