from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.models.message import MessageKind, MessageRole, MessageStatus


class MessageOut(BaseModel):
    id: UUID
    conversation_id: UUID
    game_session_id: UUID | None = None
    game_round_id: UUID | None = None
    role: MessageRole
    kind: MessageKind
    content: str
    status: MessageStatus
    client_message_id: str | None = None
    reply_to_message_id: UUID | None = None
    metadata_: dict | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )


class MessageHistoryList(BaseModel):
    list: list[MessageOut]
    has_more: bool
    next_cursor: str | None = None

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )


class MessageSendOut(BaseModel):
    """非流式发送消息响应。"""

    user_message: MessageOut
    assistant_message: MessageOut
    generation_id: UUID

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )
