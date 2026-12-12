from datetime import datetime

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    key: str


class ConversationOut(BaseModel):
    id: int
    key: str
    name: str
    description: str
    greeting: str
    system_prompt: str
    default_tone_key: str
    default_max_reply_len: int
    version: int
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    ai_name: str | None = Field(default=None, min_length=1, max_length=20)
    user_name: str | None = Field(default=None, min_length=1, max_length=20)
    tone_key: str | None = None
    tone_text: str | None = Field(default=None, max_length=1000)
    max_reply_len: int | None = Field(default=None, ge=10, le=500)


class MessageCreate(BaseModel):
    client_message_id: str
    content: str = Field(min_length=1, max_length=4000)
