"""助手预设模型。"""

from uuid import UUID, uuid4

from sqlalchemy import Boolean, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AssistantPreset(Base):
    """角色级默认配置。

    创建会话时会把这里的人格和行为默认值复制到 ai_configs，
    因此后续修改预设不会改变已有会话。
    """

    __tablename__ = "assistant_presets"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    key: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        nullable=False,
        comment="listen/pick/night/translate/spark",
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    greeting: Mapped[str] = mapped_column(Text, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    default_ai_name: Mapped[str] = mapped_column(String(20), nullable=False)
    default_user_name: Mapped[str] = mapped_column(String(20), nullable=False)
    default_tone_key: Mapped[str | None] = mapped_column(String(50), nullable=True)
    default_tone_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_max_reply_len: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        Index(
            "ix_assistant_presets_active_sort",
            "is_active",
            "sort_order",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<AssistantPreset(id={self.id}, key={self.key}, "
            f"version={self.version}, name={self.name})>"
        )
