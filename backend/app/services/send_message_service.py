"""同步发送消息用例（普通 JSON）。

只依赖 LLMCompleter.complete()，不引用任何 SSE 事件或响应编码。
共享的校验、幂等、T1/T2、上下文和失败落库由 GenerationLifecycle 处理。

阅读顺序：
1. lifecycle.prepare() 完成校验和 T1 落库；
2. lifecycle.build_messages() 构建模型上下文；
3. llm_completer.complete() 一次性等待完整回复；
4. 成功走 lifecycle.complete_generation()，失败走 mark_generation_failed()。
"""

import logging
from uuid import UUID

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError
from app.llm.contracts import LLMCompleter
from app.schemas.conversation import MessageCreate
from app.schemas.message import MessageSendOut
from app.services.generation_lifecycle import (
    ExistingGenerationResult,
    GenerationLifecycle,
    PreparedGeneration,
)

logger = logging.getLogger("app.chat.sync")


class SendMessageService:
    """普通 JSON 发送入口，不感知流式协议。"""

    def __init__(
        self,
        lifecycle: GenerationLifecycle,
        llm_completer: LLMCompleter,
    ) -> None:
        self.lifecycle = lifecycle
        self.llm_completer = llm_completer

    async def send_message(
        self,
        conversation_id: UUID,
        payload: MessageCreate,
        user_id: UUID,
    ) -> MessageSendOut:
        # 共享准备阶段：校验、幂等、配置、T1 落库。
        preparation = await self.lifecycle.prepare(
            conversation_id,
            payload,
            user_id,
        )
        # 如果当前消息已经执行结果了，直接返回消息（重复条件情况）
        if isinstance(preparation, ExistingGenerationResult):
            return preparation.result

        if not isinstance(preparation, PreparedGeneration):
            raise TypeError("unexpected generation preparation type")

        # 准备阶段拿到所有信息，会话、ai 配置、llm 配置、用户消息、助手消息、运行记录
        reservation = preparation.reservation

        try:
            messages = await self.lifecycle.build_messages(reservation)
            result = await self.llm_completer.complete(
                profile=reservation.profile,
                api_key=preparation.api_key,
                messages=messages,
            )
        except AppError as exc:
            await self.lifecycle.mark_generation_failed(
                reservation,
                code=exc.code,
                message=exc.message,
            )
            raise self.lifecycle.persisted_error(exc, reservation) from exc
        except Exception as exc:
            logger.exception(
                "Unexpected sync generation error conversation_id=%s generation_id=%s",
                reservation.conversation.id,
                reservation.generation_run.id,
            )
            await self.lifecycle.mark_generation_failed(
                reservation,
                code=ErrorCode.INTERNAL_ERROR,
                message="模型回复生成失败，请稍后重试",
            )
            raise self.lifecycle.internal_error(reservation) from exc

        # 共享完成阶段：T2 更新消息、usage、标题。
        return await self.lifecycle.complete_generation(reservation, result)
