"""模型调用层的公共契约。

业务 Service 只认识这里的统一消息、统一结果和流式事件，
不直接认识 Chat Completions 或 Responses 的原始 JSON 结构。

同步发送和 SSE 发送不要互相依赖：
- SendMessageService 只依赖 LLMCompleter.complete()；
- StreamMessageService 只依赖 LLMStreamer.stream()；
- 两种传输只在 GenerationLifecycle 这一层共享业务状态机。
"""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from app.models.llm_profiles import LLMProfile


@dataclass(frozen=True)
class LLMMessage:
    """发送给模型的统一消息结构。"""

    role: str
    content: str


@dataclass(frozen=True)
class LLMResult:
    """模型调用返回给业务层的统一完整结果。

    同步调用直接返回它；SSE 调用在所有文本片段收齐后，也会组装成它，
    再交给共享的 GenerationLifecycle 保存最终消息。
    """

    content: str
    input_tokens: int = 0
    output_tokens: int = 0
    finish_reason: str | None = None


@dataclass(frozen=True)
class LLMTextDelta:
    """流式响应中的一个新增文本片段，不是完整全文。"""

    text: str


@dataclass(frozen=True)
class LLMUsage:
    """模型返回的 token 用量。"""

    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class LLMCompleted:
    """流式响应正常结束。"""

    finish_reason: str | None = None


LLMStreamEvent = LLMTextDelta | LLMUsage | LLMCompleted

# TODO：这个适配器是怎么执行的
class LLMCompleter(Protocol):
    """同步调用能力：一次性返回完整文本。"""

    async def complete(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> LLMResult: ...


class LLMStreamer(Protocol):
    """流式调用能力：按事件逐步返回文本、usage 和结束状态。"""

    def stream(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> AsyncIterator[LLMStreamEvent]: ...


class LLMAdapter(LLMCompleter, LLMStreamer, Protocol):
    """同时支持同步和流式的协议适配器接口。"""

ClientFactory = Callable[[LLMProfile, str | None], Any]
