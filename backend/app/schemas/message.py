from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.models.message import MessageRole, MessageKind, MessageStatus


class MessageOut(BaseModel):
    id: UUID
    conversation_id: UUID
    role: MessageRole
    kind: MessageKind
    content: str
    status: MessageStatus
    client_message_id: UUID | None = None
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
    cursor: str | None = None

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )
