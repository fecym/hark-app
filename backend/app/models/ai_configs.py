# | 字段                     | 类型        | 约束                                  | 说明           |
# | ------------------------ | ----------- | ------------------------------------- | -------------- |
# | id                       | UUID        | PK                                    | 配置 ID        |
# | conversation_id          | UUID        | FK conversations.id, unique, not null | 所属会话       |
# | ai_name                  | varchar(20) | not null                              | AI 自称        |
# | user_name                | varchar(20) | not null                              | 用户称呼       |
# | tone_template_id         | UUID        | FK tone_templates.id, nullable        | 来源模板       |
# | tone_key                 | varchar(50) | nullable                              | 内置/模板 key  |
# | tone_text                | text        | not null                              | 实际生效描述   |
# | max_reply_len            | int         | not null                              | 回复字数上限   |
# | assistant_system_prompt  | text        | not null                              | 角色提示词快照 |
# | assistant_preset_version | int         | not null                              | 角色预设版本   |
# | version                  | int         | not null, default 1                   | 配置版本       |
# | created_at               | datetime    | not null                              | 创建时间       |
# | updated_at               | datetime    | not null                              | 更新时间       |
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String, Text, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AiConfigs(Base):
    __tablename__ = "ai_configs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # 会话与配置一对一
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), unique=True, nullable=False)
    ai_name: Mapped[str] = mapped_column(String(20), nullable=False, comment="AI 自称")
    user_name: Mapped[str] = mapped_column(String(20), nullable=False, comment="用户称呼")
    tone_template_id: Mapped[UUID | None] = mapped_column(ForeignKey("tone_templates.id", ondelete="SET NULL"), nullable=True,
                                                          comment="来源模板")
    tone_key: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="内置/模板 key")
    tone_text: Mapped[str] = mapped_column(Text, nullable=False, comment="实际生效描述")
    max_reply_len: Mapped[int] = mapped_column(Integer, nullable=False, comment="回复字数上限")
    assistant_system_prompt: Mapped[str] = mapped_column(Text, nullable=False, comment="角色提示词快照")
    assistant_preset_version: Mapped[int] = mapped_column(Integer, nullable=False, comment="角色预设版本")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment="配置版本")

    def __repr__(self) -> str:
        return f"<AiConfigs(id={self.id}, conversation_id={self.conversation_id}, ai_name={self.ai_name}, user_name={self.user_name}, tone_template_id={self.tone_template_id}, tone_key={self.tone_key}, tone_text={self.tone_text}, max_reply_len={self.max_reply_len}, assistant_system_prompt={self.assistant_system_prompt}, assistant_preset_version={self.assistant_preset_version}, version={self.version})>"
