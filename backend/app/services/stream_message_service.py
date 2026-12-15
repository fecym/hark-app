"""SSE 发送消息用例（业务事件层）。

职责边界：
- 只依赖 LLMStreamer.stream()，不引用同步的 LLMCompleter.complete()；
- 只产生 StreamEvent 业务事件，不拼接 `event:` / `data:` 字符串；
- 准备阶段统一委托给 GenerationLifecycle.prepare_generation()；
- 由路由层把 StreamEvent 编码成真正的 SSE 响应。

同步和 SSE 共享同一套 prepare_generation()，区别只在准备完成后
调用 complete() 还是 stream()。
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError
from app.llm.types import (
    LLMCompleted,
    LLMResult,
    LLMStreamer,
    LLMTextDelta,
    LLMUsage,
)
from app.models.message import MessageStatus
from app.schemas.conversation import MessageCreate
from app.schemas.message import MessageSendOut
from app.services.generation_lifecycle import (
    ExistingGenerationResult,
    GenerationLifecycle,
    GenerationReservation,
    PreparationResult,
    PreparedGeneration,
)

logger = logging.getLogger("app.chat.stream")


@dataclass
class StreamEvent:
    """业务事件，由路由层转换成 SSE 的 event/data 格式。

    这里故意不返回原始字符串，否则 Service 就会和 HTTP SSE 格式绑死，
    以后换成 WebSocket 或其它推送方式时又要重写业务代码。
    """

    event: str
    data: dict[str, Any]


class StreamMessageService:
    """流式发送入口，只负责生成事件和推进消息状态。"""

    def __init__(
        self,
        lifecycle: GenerationLifecycle,
        llm_streamer: LLMStreamer,
    ) -> None:
        self.lifecycle = lifecycle
        self.llm_streamer = llm_streamer

    async def prepare(
        self,
        conversation_id: UUID,
        payload: MessageCreate,
        user_id: UUID,
    ) -> PreparationResult:
        """在创建 StreamingResponse 前完成统一准备。

        这里只做一次委托，真正的校验、幂等、T1 和上下文构建都在
        GenerationLifecycle.prepare_generation() 中完成，和同步入口完全一致。

        FastAPI 一旦返回 StreamingResponse，HTTP 头就已经发出，无法再按普通
        JSON 返回 4xx。因此 SSE 路由必须在返回响应前调用本方法。
        """
        return await self.lifecycle.prepare_generation(
            conversation_id,
            payload,
            user_id,
        )

    async def stream(
        self,
        preparation: PreparationResult,
    ) -> AsyncIterator[StreamEvent]:
        """消费统一准备结果：幂等命中重放，新生成走模型流。"""
        if isinstance(preparation, ExistingGenerationResult):
            async for event in self._replay_existing(preparation.result):
                yield event
            return

        if not isinstance(preparation, PreparedGeneration):
            raise TypeError("unexpected generation preparation type")

        async for event in self._stream_generation(preparation):
            yield event

    async def _stream_generation(
        self,
        prepared: PreparedGeneration,
    ) -> AsyncIterator[StreamEvent]:
        """把模型流转换为业务事件，并维护消息/GenerationRun 状态。"""
        reservation = prepared.reservation
        messages = prepared.messages

        # T1 已提交，先把三个稳定 ID 发给前端。
        # 前端据此把临时用户消息替换成真实 ID，并创建 assistant 占位消息。
        yield StreamEvent(
            event="meta",
            data={
                "userMessageId": str(reservation.user_message.id),
                "assistantMessageId": str(reservation.assistant_message.id),
                "generationId": str(reservation.generation_run.id),
            },
        )

        # 流式 delta 只保存在内存里并实时发给前端，不中途写数据库。
        # 成功、失败、客户端取消三条最终分支会统一把结果落库。
        chunks: list[str] = []
        input_tokens = 0
        output_tokens = 0
        finish_reason: str | None = None
        received_completed = False
        finalized = False

        model_stream = self.llm_streamer.stream(
            profile=reservation.profile,
            api_key=prepared.api_key,
            messages=messages,
        )

        try:
            try:
                async for event in model_stream:
                    if isinstance(event, LLMTextDelta):
                        chunks.append(event.text)
                        yield StreamEvent(
                            event="delta",
                            data={"text": event.text},
                        )

                    elif isinstance(event, LLMUsage):
                        input_tokens = event.input_tokens
                        output_tokens = event.output_tokens
                        yield StreamEvent(
                            event="usage",
                            data={
                                "inputTokens": input_tokens,
                                "outputTokens": output_tokens,
                            },
                        )

                    elif isinstance(event, LLMCompleted):
                        received_completed = True
                        finish_reason = event.finish_reason
            finally:
                # async for 在外部任务被取消时并不保证立刻关闭内层生成器；
                # 手动 aclose() 让 LLMClient 私有流方法的 finally 立即释放连接。
                close = getattr(model_stream, "aclose", None)
                if close is not None:
                    try:
                        await close()
                    except Exception:
                        logger.exception(
                            "failed to close model stream generation_id=%s",
                            reservation.generation_run.id,
                        )

            if not received_completed:
                raise AppError(
                    code=ErrorCode.EXTERNAL_SERVICE_ERROR,
                    message="模型流式响应提前结束",
                    status_code=502,
                )

            content = "".join(chunks)
            if not content.strip():
                raise AppError(
                    code=ErrorCode.EXTERNAL_SERVICE_ERROR,
                    message="模型返回内容为空",
                    status_code=502,
                )

            result = LLMResult(
                content=content,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                finish_reason=finish_reason,
            )
            message_out = await self.lifecycle.complete_generation(
                reservation,
                result,
            )
            # 先标记 finalized，再 yield done：
            # 如果发送 done 时客户端恰好断开，不应该再把已完成的消息改成 cancelled。
            finalized = True
            yield StreamEvent(
                event="done",
                data={
                    "messageId": str(message_out.assistant_message.id),
                    "status": MessageStatus.completed.value,
                    "userMessageId": str(message_out.user_message.id),
                    "generationId": str(message_out.generation_id),
                },
            )

        except asyncio.CancelledError:
            # 客户端关闭浏览器、点击“停止生成”或反向代理断开时进入这里。
            # 已收到的部分文本仍然值得保存，避免刷新页面后完全丢失。
            if not finalized:
                try:
                    await self.lifecycle.mark_generation_cancelled(
                        reservation,
                        partial_content="".join(chunks),
                    )
                except Exception:
                    logger.exception(
                        "failed to mark stream cancelled generation_id=%s",
                        reservation.generation_run.id,
                    )
            raise

        except AppError as exc:
            partial_content = "".join(chunks)
            await self._mark_failed_safely(
                reservation,
                code=exc.code,
                message=exc.message,
                partial_content=partial_content,
            )
            persisted = self.lifecycle.persisted_error(exc, reservation)
            yield StreamEvent(
                event="error",
                data=self._error_event_data(
                    code=persisted.code,
                    message=persisted.message,
                    reservation=reservation,
                    extra=persisted.data if isinstance(persisted.data, dict) else None,
                ),
            )

        except Exception:
            logger.exception(
                "unexpected stream generation error conversation_id=%s generation_id=%s",
                reservation.conversation.id,
                reservation.generation_run.id,
            )
            partial_content = "".join(chunks)
            await self._mark_failed_safely(
                reservation,
                code=ErrorCode.INTERNAL_ERROR,
                message="模型回复生成失败，请稍后重试",
                partial_content=partial_content,
            )
            yield StreamEvent(
                event="error",
                data=self._error_event_data(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="模型回复生成失败，请稍后重试",
                    reservation=reservation,
                ),
            )

    async def _replay_existing(
        self,
        result: MessageSendOut,
    ) -> AsyncIterator[StreamEvent]:
        """幂等命中时，用 SSE 事件重放已有结果，不再调用模型。

        同一个 clientMessageId 已经生成过时，SSE 仍然保持 SSE 格式，
        这样前端不需要在 SSE 传输里再写一套“处理普通 JSON”的分支。
        """
        user_message = result.user_message
        assistant_message = result.assistant_message

        yield StreamEvent(
            event="meta",
            data={
                "userMessageId": str(user_message.id),
                "assistantMessageId": str(assistant_message.id),
                "generationId": str(result.generation_id),
            },
        )

        if assistant_message.content:
            yield StreamEvent(
                event="delta",
                data={"text": assistant_message.content},
            )

        if assistant_message.status in {
            MessageStatus.completed,
            MessageStatus.cancelled,
        }:
            yield StreamEvent(
                event="done",
                data={
                    "messageId": str(assistant_message.id),
                    "status": assistant_message.status.value,
                    "userMessageId": str(user_message.id),
                    "generationId": str(result.generation_id),
                },
            )
            return

        # 已存在的消息若是 failed/pending/streaming，不重新调用模型，
        # 直接把上次持久化的错误作为 SSE error 事件返回。
        metadata = assistant_message.metadata_ or {}
        error_code = metadata.get("errorCode", int(ErrorCode.INTERNAL_ERROR))
        error_message = metadata.get("message", "消息生成失败")
        yield StreamEvent(
            event="error",
            data={
                "code": (
                    error_code
                    if isinstance(error_code, int)
                    else int(ErrorCode.INTERNAL_ERROR)
                ),
                "message": (
                    error_message
                    if isinstance(error_message, str)
                    else "消息生成失败"
                ),
                "persisted": True,
                "userMessageId": str(user_message.id),
                "assistantMessageId": str(assistant_message.id),
                "generationId": str(result.generation_id),
            },
        )

    async def _mark_failed_safely(
        self,
        reservation: GenerationReservation,
        *,
        code: int,
        message: str,
        partial_content: str | None = None,
    ) -> None:
        """失败状态落库失败时只记录日志，保证 SSE 仍能返回 error 事件。"""
        try:
            await self.lifecycle.mark_generation_failed(
                reservation,
                code=code,
                message=message,
                partial_content=partial_content,
            )
        except Exception:
            logger.exception(
                "failed to persist stream failure generation_id=%s",
                reservation.generation_run.id,
            )

    @staticmethod
    def _error_event_data(
        *,
        code: int,
        message: str,
        reservation: GenerationReservation,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """组装 SSE error 事件；已落库 ID 让前端可以直接更新对应消息。"""
        data = dict(extra) if extra else {}
        data.update(
            {
                "code": int(code),
                "message": message,
                "persisted": True,
                "userMessageId": str(reservation.user_message.id),
                "assistantMessageId": str(reservation.assistant_message.id),
                "generationId": str(reservation.generation_run.id),
            }
        )
        return data
