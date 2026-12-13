"""助手预设的响应模型。"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AssistantOut(BaseModel):
    """面向前端的助手预设，不包含内部 systemPrompt。"""

    id: UUID
    key: str
    version: int
    name: str
    description: str
    greeting: str
    default_ai_name: str = Field(..., alias="defaultAiName")
    default_user_name: str = Field(..., alias="defaultUserName")
    default_tone_key: str | None = Field(default=None, alias="defaultToneKey")
    default_tone_text: str | None = Field(default=None, alias="defaultToneText")
    default_max_reply_len: int = Field(..., alias="defaultMaxReplyLen")
    is_active: bool = Field(..., alias="isActive")
    sort_order: int = Field(..., alias="sortOrder")

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )
