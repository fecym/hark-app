"""根据 LLM Profile 选择协议适配器。"""

from app.core.error_codes import ErrorCode
from app.core.exceptions import ConflictError
from app.llm.chat_completions_adapter import ChatCompletionsAdapter
from app.llm.contracts import ClientFactory, LLMAdapter
from app.llm.responses_adapter import ResponsesAdapter
from app.models.llm_profiles import LLMProfile, LLMProtocol


def build_llm_adapter(
    profile: LLMProfile,
    client_factory: ClientFactory | None = None,
) -> LLMAdapter:
    """根据 profile.api_protocol 选择实现，未知协议显式报错。"""
    if profile.api_protocol == LLMProtocol.chat_completions.value:
        return ChatCompletionsAdapter(client_factory)

    if profile.api_protocol == LLMProtocol.responses.value:
        return ResponsesAdapter(client_factory)

    raise ConflictError(
        f"不支持的模型 API 协议：{profile.api_protocol}",
        code=ErrorCode.PRECONDITION_FAILED,
    )
