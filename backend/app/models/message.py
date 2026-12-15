from collections.abc import Callable
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# | 字段                | 类型        | 约束                          | 说明                                         |
# | ------------------- | ----------- | ----------------------------- | -------------------------------------------- |
# | id                  | UUID        | PK                            | 消息 ID                                      |
# | conversation_id     | UUID        | FK conversations.id, not null | 所属会话                                     |
# | role                | varchar(20) | not null                      | user/assistant/system                        |
# | kind                | varchar(30) | not null                      | chat/greeting/gameQuestion/...               |
# | content             | text        | not null                      | 消息内容                                     |
# | status              | varchar(20) | not null                      | pending/streaming/completed/failed/cancelled |
# | client_message_id   | varchar(64) | nullable                      | 客户端幂等 ID                                |
# | reply_to_message_id | UUID        | FK messages.id, nullable      | 重试/回复关联                                |
# | metadata            | JSON        | nullable                      | 非敏感附加信息                               |
# | created_at          | datetime    | not null                      | 创建时间                                     |
# | updated_at          | datetime    | not null                      | 更新时间                                     |

class MessageRole(str, Enum):
    user = "user"
    assistant = "assistant"
    system = "system"


class MessageKind(str, Enum):
    chat = "chat"
    greeting = "greeting"
    game_question = "gameQuestion"
    game_answer = "gameAnswer"
    game_hint = "gameHint"
    game_result = "gameResult"
    game_summary = "gameSummary"


class MessageStatus(str, Enum):
    pending = "pending"
    streaming = "streaming"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


def _enum_values(e: type[Enum]) -> list[Callable[[], Any]]:
    return [m.value for m in e]


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("conversations.id"), nullable=False, comment="所属会话")
    # 游戏消息的关联；普通聊天消息这两个字段为空。
    game_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "game_sessions.id",
            name="fk_messages_game_session_id_game_sessions",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
        comment="所属游戏局",
    )
    game_round_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "game_rounds.id",
            name="fk_messages_game_round_id_game_rounds",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
        comment="所属游戏轮次",
    )
    role: Mapped[MessageRole] = mapped_column(SAEnum(
        MessageRole,
        native_enum=False,
        length=20,
        name="ck_messages_role",
        values_callable=_enum_values,
    ), nullable=False, comment="消息角色: user/assistant/system", default="user")
    kind: Mapped[MessageKind] = mapped_column(SAEnum(
        MessageKind,
        native_enum=False,
        length=30,
        name="ck_messages_kind",
        values_callable=_enum_values,
    ), nullable=False, comment="消息类型: chat/greeting/gameQuestion/...")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="消息内容")
    status: Mapped[MessageStatus] = mapped_column(SAEnum(
        MessageStatus,
        native_enum=False,
        length=20,
        name="ck_messages_status",
        values_callable=_enum_values,
    ), nullable=False,
        comment="消息状态: pending/streaming/completed/failed/cancelled",
        default="pending")
    client_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="客户端幂等 ID")
    reply_to_message_id: Mapped[UUID | None] = mapped_column(ForeignKey("messages.id"), nullable=True,
                                                             comment="重试/回复关联消息 ID")
    # metadata: Mapped[Json] = mapped_column(Json, nullable=True, comment="元数据", default={})
    # metadata 是 SQLAlchemy Declarative 的保留属性名，Base.metadata 已被 SQLAlchemy 使用。
    # 在模型里定义 metadata: Mapped[Json] = ... 会报类似：Attribute name 'metadata' is reserved when using the Declarative API.
    # 如果数据库列名必须叫 metadata，应改成：
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True, default=dict, comment="元数据")

    __table_args__ = (
        UniqueConstraint(
            "conversation_id",
            "client_message_id",
            name="uq_messages_conversation_client_message_id"
        ),
    )
