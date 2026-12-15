"""模型调用层统一入口。"""

from app.llm.chat_completions import ChatCompletionsProtocol
from app.llm.client import LLMClient
from app.llm.responses import ResponsesProtocol
from app.llm.types import (
    LLMCompleted,
    LLMCompleter,
    LLMMessage,
    LLMResult,
    LLMStreamer,
    LLMTextDelta,
    LLMUsage,
)

__all__ = [
    "ChatCompletionsProtocol",
    "LLMClient",
    "LLMCompleted",
    "LLMCompleter",
    "LLMMessage",
    "LLMResult",
    "LLMStreamer",
    "LLMTextDelta",
    "LLMUsage",
    "ResponsesProtocol",
]
