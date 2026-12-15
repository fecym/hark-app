"""模型调用门面。

这个类同时满足 LLMCompleter 和 LLMStreamer 两个窄协议：
- 同步发送服务只声明使用 LLMCompleter；
- SSE 发送服务只声明使用 LLMStreamer。

因此同步/SSE 的实现细节不会互相渗透，协议适配器的选择也只在这里发生。
协议细节全部下沉到 chat_completions_adapter / responses_adapter。
"""

from collections.abc import AsyncIterator

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError
from app.llm.contracts import (
    ClientFactory,
    LLMMessage,
    LLMResult,
    LLMStreamEvent,
)
from app.llm.factory import build_llm_adapter
from app.models.llm_profiles import LLMProfile


class LLMClient:
    """面向业务层的统一模型客户端。"""

    def __init__(self, client_factory: ClientFactory | None = None) -> None:
        # client_factory 仅用于测试时注入假 SDK 客户端。
        self.client_factory = client_factory

    async def complete(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> LLMResult:
        # 1. 根据 apiProtocol 选择适配器。
        adapter = build_llm_adapter(profile, self.client_factory)

        # 2. 适配器负责一种协议；返回统一的 LLMResult。
        result = await adapter.complete(
            profile=profile,
            api_key=api_key,
            messages=messages,
        )

        # 3. 模型返回空文本时统一按外部服务异常处理。
        if not result.content.strip():
            raise AppError(
                code=ErrorCode.EXTERNAL_SERVICE_ERROR,
                message="模型返回内容为空",
                status_code=502,
            )

        return result

    async def stream(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> AsyncIterator[LLMStreamEvent]:
        """流式调用的统一门面，协议差异由对应 Adapter 处理。

        显式关闭内层 async generator，确保客户端断开时 Adapter 的 finally
        能立刻执行 close_client()，而不是等垃圾回收才释放 HTTP 连接。
        """
        adapter = build_llm_adapter(profile, self.client_factory)
        adapter_stream = adapter.stream(
            profile=profile,
            api_key=api_key,
            messages=messages,
        )
        try:
            async for event in adapter_stream:
                yield event
        finally:
            close = getattr(adapter_stream, "aclose", None)
            if close is not None:
                await close()
