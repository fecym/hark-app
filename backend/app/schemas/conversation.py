from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.schemas.ai_config import AIConfigOut
from app.schemas.message import MessageOut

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


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    # assistant_preset_id: UUID
    assistant_key: str
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,  # 自动把 snake_case 转成 camelCase 给前端
        populate_by_name=True,
    )

class ConversationBaseOut(BaseModel):
    id: UUID
    user_id: UUID
    assistant_preset_id: UUID
    title: str
    status: str
    last_message_at: datetime | None
    title_source: str
    title_generated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    archived_at: datetime | None
    # 必加：允许从 ORM 对象的属性读取数据
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,  # 自动把 snake_case 转成 camelCase 给前端
        populate_by_name=True,
    )


class ConversationSummaryOut(BaseModel):
    """会话列表项。

    列表接口只返回列表页需要的字段，不返回完整 AIConfig 和消息列表，
    同时补充前端需要的 assistantKey 和最近一条消息预览。
    """

    id: UUID
    title: str
    assistant_key: str
    status: str
    title_source: str
    title_generated_at: datetime | None
    last_message_at: datetime | None
    message_preview: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )


class ConversationOut(ConversationBaseOut):

    ai_config: AIConfigOut | None
    messages: list[MessageOut] | None = None # 加上 = None 可以非必要



class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    status: Literal["active", "archived", "deleted"] = Field(default='active')
    # last_message_at: datetime | None = Field(default=None, alias="lastMessageAt")
    # deleted_at: datetime | None = Field(default=None, alias="deletedAt")
    # archived_at: datetime | None = Field(default=None, alias="archivedAt")


class MessageCreate(BaseModel):
    client_message_id: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=4000)

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )
