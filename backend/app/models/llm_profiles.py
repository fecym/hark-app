from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# | 字段               | 类型         | 约束                  | 说明                         |
# | ------------------ | ------------ | --------------------- | ---------------------------- |
# | id                 | UUID         | PK                    | Profile ID                   |
# | scope              | varchar(20)  | not null              | system/user                  |
# | user_id            | UUID         | FK users.id, nullable | system 为 NULL，user 为本人  |
# | name               | varchar(50)  | not null              | 配置名称                     |
# | provider           | varchar(50)  | not null              | openai_compatible/ollama/... |
# | base_url           | varchar(500) | not null              | 模型服务地址                 |
# | api_key_ciphertext | text         | nullable              | 加密后的 API Key             |
# | api_key_last4      | varchar(4)   | nullable              | 展示掩码                     |
# | model              | varchar(100) | not null              | 模型名称                     |
# | timeout_seconds    | int          | not null              | 请求超时                     |
# | temperature        | decimal(3,2) | not null              | 默认温度                     |
# | max_output_tokens  | int          | not null              | 最大输出                     |
# | is_default         | boolean      | not null              | 是否默认 Profile             |
# | is_active          | boolean      | not null              | 是否启用                     |
# | created_by_id      | UUID         | FK users.id, nullable | 创建人                       |
# | created_at         | datetime     | not null              | 创建时间                     |
# | updated_at         | datetime     | not null              | 更新时间                     |

class LLMProtocol(str, Enum):
    """模型服务接口协议。"""

    chat_completions = "chat_completions"
    responses = "responses"


class LLMProfile(Base):
    __tablename__ = "llm_profiles"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    scope: Mapped[str] = mapped_column(String(20), default='user', nullable=False,
                                       comment='可选值：system/user，预留字段，目前统一 user')
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True,
                                          comment='所有者用户ID')
    name: Mapped[str] = mapped_column(String(50), nullable=False, comment='配置名称')
    provider: Mapped[str] = mapped_column(String(50), nullable=False, comment='提供者')
    base_url: Mapped[str] = mapped_column(String(500), nullable=False, comment='基础URL')
    api_protocol: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=LLMProtocol.chat_completions.value,
        server_default=LLMProtocol.chat_completions.value,
        comment='API 协议: chat_completions/responses',
    )
    api_key_ciphertext: Mapped[str | None] = mapped_column(String(255), nullable=True, comment='加密后的API密钥')
    api_key_last4: Mapped[str | None] = mapped_column(String(4), nullable=True, comment='API密钥最后四位')
    model_name: Mapped[str] = mapped_column(String(100), nullable=False, comment='模型名称')
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False, comment='超时秒数')
    temperature: Mapped[float | None] = mapped_column(
        Float,
        default=None,
        nullable=True,
        comment='温度；NULL 表示不传，使用模型默认值',
    )
    max_output_tokens: Mapped[int] = mapped_column(Integer, default=2048, nullable=False, comment='最大输出令牌数')
    # 只能有一个默认配置，有一个启用配置
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment='是否默认配置')
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment='是否启用')
    created_by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True,
                                                comment='创建者用户ID')

    @property
    def has_api_key(self) -> bool:
        """响应模型使用，不把 ciphertext 暴露给前端。"""
        return self.api_key_ciphertext is not None

    # postgresql_where=(is_default == True) 依然会报错，使用 text("is_default = true") 替代
    __table_args__ = (
        # 同一 user_id 下，只允许有一条 is_default=True 的记录
        Index(
            "ix_llm_profile_unique_default",
            "user_id",
            unique=True,
            postgresql_where=text("is_default = true")
        ),
        # 同一 user_id 下，只允许有一条 is_active=True 的记录
        Index(
            "ix_llm_profile_unique_active",
            "user_id",
            unique=True,
            postgresql_where=text("is_active = true")
        ),
    )
