"""LLM Profile 的请求和响应模型。"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.models.llm_profiles import LLMProtocol


class LLMProfileCreate(BaseModel):
    """创建模型配置。API Key 只允许写入，不允许通过响应返回。"""

    name: str = Field(..., max_length=50)
    provider: str = Field(..., max_length=50)
    api_protocol: LLMProtocol = Field(
        default=LLMProtocol.chat_completions,
        alias="apiProtocol",
    )
    base_url: str = Field(..., alias="baseUrl", max_length=500)
    api_key: SecretStr | None = Field(default=None, alias="apiKey")
    model_name: str = Field(..., alias="model", max_length=100)
    timeout_seconds: int = Field(default=60, alias="timeoutSeconds", ge=1)
    # 某些推理模型不接受 temperature，为空时模型客户端不会发送该参数。
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_output_tokens: int = Field(default=2048, alias="maxOutputTokens", ge=1)
    is_active: bool = Field(default=True, alias="isActive")

    model_config = ConfigDict(populate_by_name=True)


class LLMProfileUpdate(BaseModel):
    """更新模型配置。

    apiKey:
    - 字段不传：保留原 Key；
    - 字段传 null 或空字符串：清空 Key；
    - 字段传非空字符串：加密后替换原 Key。
    """

    name: str | None = Field(default=None, max_length=50)
    provider: str | None = Field(default=None, max_length=50)
    api_protocol: LLMProtocol | None = Field(default=None, alias="apiProtocol")
    base_url: str | None = Field(default=None, alias="baseUrl", max_length=500)
    api_key: SecretStr | None = Field(default=None, alias="apiKey")
    model_name: str | None = Field(default=None, alias="model", max_length=100)
    timeout_seconds: int | None = Field(default=None, alias="timeoutSeconds", ge=1)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_output_tokens: int | None = Field(default=None, alias="maxOutputTokens", ge=1)
    is_active: bool | None = Field(default=None, alias="isActive")

    model_config = ConfigDict(populate_by_name=True)


class LLMProfileOut(BaseModel):
    """安全的模型配置响应，不包含明文 Key 或密文。"""

    id: UUID
    name: str
    provider: str
    api_protocol: LLMProtocol = Field(..., alias="apiProtocol")
    base_url: str = Field(..., alias="baseUrl")
    model_name: str = Field(..., alias="model")
    timeout_seconds: int = Field(..., alias="timeoutSeconds")
    temperature: float | None
    max_output_tokens: int = Field(..., alias="maxOutputTokens")
    is_default: bool = Field(..., alias="isDefault")
    is_active: bool = Field(..., alias="isActive")
    has_api_key: bool = Field(..., alias="hasApiKey")
    api_key_last4: str | None = Field(default=None, alias="apiKeyLast4")
    created_at: datetime = Field(..., alias="createdAt")
    updated_at: datetime = Field(..., alias="updatedAt")

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )
