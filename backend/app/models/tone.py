"""语气模板模型。"""

from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ToneTemplate(Base):
    """内置或用户自定义语气模板。"""

    __tablename__ = "tone_templates"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        comment="NULL 表示内置模板",
    )
    key: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(12), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "name",
            name="uq_tone_templates_owner_name",
        ),
        Index(
            "ix_tone_templates_owner_active",
            "owner_user_id",
            "is_active",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<ToneTemplate(id={self.id}, key={self.key}, "
            f"name={self.name}, is_builtin={self.is_builtin})>"
        )
