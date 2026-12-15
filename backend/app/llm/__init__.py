"""模型协议适配层。"""

from app.llm.client import LLMClient
from app.llm.contracts import (
    LLMCompleted,
    LLMMessage,
    LLMResult,
    LLMTextDelta,
    LLMUsage,
)

__all__ = [
    "LLMClient",
    "LLMCompleted",
    "LLMMessage",
    "LLMResult",
    "LLMTextDelta",
    "LLMUsage",
]
