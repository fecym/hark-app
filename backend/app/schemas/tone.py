"""语气模板请求和响应模型。"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ToneWriteInput(BaseModel):
    name: str = Field(min_length=1, max_length=12)
    description: str = Field(min_length=1, max_length=1000)


class ToneOut(BaseModel):
    id: UUID
    key: str
    name: str
    description: str
    is_builtin: bool = Field(..., alias="isBuiltin")
    is_active: bool = Field(..., alias="isActive")
    sort_order: int = Field(..., alias="sortOrder")

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )
