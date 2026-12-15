"""模型调用统一入口。

这里只做三件事：
1. 根据 profile.api_protocol 选择 Chat Completions 或 Responses 实现；
2. 统一检查空内容；
3. 在模型调用边界记录调试日志。

具体协议实现分别在：
- chat_completions.py：Chat Completions 的同步和流式逻辑；
- responses.py：Responses 的同步和流式逻辑。

这样调用链短且边界清楚：

    SendMessageService / StreamMessageService
      -> LLMClient.complete() / LLMClient.stream()
        -> ChatCompletionsProtocol 或 ResponsesProtocol
          -> AsyncOpenAI SDK
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError, ConflictError
from app.llm.chat_completions import ChatCompletionsProtocol
from app.llm.responses import ResponsesProtocol
from app.llm.sdk import SDKClientFactory
from app.llm.types import (
    LLMMessage,
    LLMResult,
    LLMStreamEvent,
)
from app.models.llm_profiles import LLMProfile, LLMProtocol

logger = logging.getLogger("app.llm.client")

# 两个协议实现具有相同的 complete/stream 方法，但不要求继承同一个基类。
ProtocolImpl = ChatCompletionsProtocol | ResponsesProtocol


class LLMClient:
    """面向业务层的统一模型客户端。"""

    def __init__(self, client_factory: SDKClientFactory | None = None) -> None:
        # client_factory 仅用于单元测试注入假 SDK 客户端。
        self.client_factory = client_factory

    def _select_protocol(self, profile: LLMProfile) -> ProtocolImpl:
        """按 api_protocol 选择真正的协议实现。"""
        if profile.api_protocol == LLMProtocol.chat_completions.value:
            return ChatCompletionsProtocol(self.client_factory)
        if profile.api_protocol == LLMProtocol.responses.value:
            return ResponsesProtocol(self.client_factory)
        raise ConflictError(
            f"不支持的模型 API 协议：{profile.api_protocol}",
            code=ErrorCode.PRECONDITION_FAILED,
        )

    async def complete(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> LLMResult:
        """同步调用：一次性等待完整结果。"""
        protocol_impl = self._select_protocol(profile)
        started_at = time.monotonic()
        logger.info(
            "llm complete start protocol=%s provider=%s model=%s",
            profile.api_protocol,
            profile.provider,
            profile.model_name,
        )

        try:
            result = await protocol_impl.complete(
                profile=profile,
                api_key=api_key,
                messages=messages,
            )

            # 两个协议都统一做空内容判断，业务 Service 不重复判断。
            if not result.content.strip():
                raise AppError(
                    code=ErrorCode.EXTERNAL_SERVICE_ERROR,
                    message="模型返回内容为空",
                    status_code=502,
                )
        except AppError as exc:
            logger.warning(
                "llm complete failed protocol=%s provider=%s model=%s "
                "code=%s message=%s",
                profile.api_protocol,
                profile.provider,
                profile.model_name,
                exc.code,
                exc.message,
            )
            raise
        except Exception:
            logger.exception(
                "llm complete unexpected error protocol=%s provider=%s model=%s",
                profile.api_protocol,
                profile.provider,
                profile.model_name,
            )
            raise

        logger.info(
            "llm complete success protocol=%s provider=%s model=%s elapsed_ms=%s",
            profile.api_protocol,
            profile.provider,
            profile.model_name,
            int((time.monotonic() - started_at) * 1000),
        )
        return result

    async def stream(
        self,
        *,
        profile: LLMProfile,
        api_key: str | None,
        messages: list[LLMMessage],
    ) -> AsyncIterator[LLMStreamEvent]:
        """流式调用：按统一事件逐步返回。"""
        protocol_impl = self._select_protocol(profile)
        started_at = time.monotonic()
        logger.info(
            "llm stream start protocol=%s provider=%s model=%s",
            profile.api_protocol,
            profile.provider,
            profile.model_name,
        )

        model_stream = protocol_impl.stream(
            profile=profile,
            api_key=api_key,
            messages=messages,
        )

        try:
            async for event in model_stream:
                yield event
        except asyncio.CancelledError:
            # 客户端停止或断连不是失败，只记录生命周期日志。
            logger.info(
                "llm stream cancelled protocol=%s provider=%s model=%s",
                profile.api_protocol,
                profile.provider,
                profile.model_name,
            )
            raise
        except AppError as exc:
            logger.warning(
                "llm stream failed protocol=%s provider=%s model=%s "
                "code=%s message=%s",
                profile.api_protocol,
                profile.provider,
                profile.model_name,
                exc.code,
                exc.message,
            )
            raise
        except Exception:
            logger.exception(
                "llm stream unexpected error protocol=%s provider=%s model=%s",
                profile.api_protocol,
                profile.provider,
                profile.model_name,
            )
            raise
        else:
            logger.info(
                "llm stream finish protocol=%s provider=%s model=%s elapsed_ms=%s",
                profile.api_protocol,
                profile.provider,
                profile.model_name,
                int((time.monotonic() - started_at) * 1000),
            )
        finally:
            # 显式关闭内层 async generator，让协议实现的 finally 立刻关闭 SDK 客户端。
            close = getattr(model_stream, "aclose", None)
            if close is not None:
                await close()
