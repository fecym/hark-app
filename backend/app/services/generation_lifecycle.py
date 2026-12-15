"""一次模型生成的共享业务生命周期。

同步 JSON 和 SSE 两个入口都依赖这里，但这里完全不知道 HTTP JSON/SSE：
- 负责校验、幂等、T1、上下文构建、T2、失败、取消；
- 不负责调用 `complete()` 还是 `stream()`；
- 不负责把事件编码成 SSE 字符串。

这样同步和流式只共享“业务状态机”，不互相依赖对方的传输实现。
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError, BusinessRuleError, ConflictError
from app.llm.types import LLMMessage, LLMResult
from app.models import AiConfigs, Conversation, GenerationRun, Message
from app.models.llm_profiles import LLMProfile
from app.models.message import MessageKind, MessageRole, MessageStatus
from app.schemas.conversation import MessageCreate
from app.schemas.message import MessageOut, MessageSendOut
from app.services.conversation_service import ConversationService
from app.services.llm_profiles_service import LLMProfilesService
from app.utils.time import utc_now, utc_now_naive

logger = logging.getLogger("app.chat.lifecycle")

CONTEXT_MESSAGE_LIMIT = 20
AUTO_TITLE_MAX_LENGTH = 20


@dataclass
class GenerationReservation:
    """T1 之后保留在内存中的生成上下文。"""

    conversation: Conversation
    ai_config: AiConfigs
    profile: LLMProfile
    user_message: Message
    assistant_message: Message
    generation_run: GenerationRun


@dataclass
class PreparedGeneration:
    """完成全部准备、可以直接调用模型的新生成任务。"""

    reservation: GenerationReservation
    api_key: str | None
    messages: list[LLMMessage]


@dataclass
class ExistingGenerationResult:
    """幂等命中的已有生成结果，不需要再次调用模型。"""

    result: MessageSendOut


PreparationResult = PreparedGeneration | ExistingGenerationResult


def make_conversation_title(text: str) -> str:
    """MVP 标题规则：折叠空白并截断第一条用户消息，不调用模型。"""
    compact = " ".join(text.split()).strip()
    if not compact:
        return "新的对话"
    if len(compact) <= AUTO_TITLE_MAX_LENGTH:
        return compact
    return f"{compact[: AUTO_TITLE_MAX_LENGTH - 1]}…"


class GenerationLifecycle:
    """同步和流式生成共用的准备、落库、完成与失败处理。"""

    def __init__(
        self,
        db: AsyncSession,
        conversation_service: ConversationService,
        llm_profiles_service: LLMProfilesService,
    ) -> None:
        self.db = db
        self.conversation_service = conversation_service
        self.llm_profiles_service = llm_profiles_service

    async def prepare_generation(
        self,
        conversation_id: UUID,
        payload: MessageCreate,
        user_id: UUID,
    ) -> PreparationResult:
        """完成所有模型调用前的准备工作。

        同步 JSON 和 SSE 共用这一份准备逻辑，统一完成：

        1. 输入校验、会话归属和 active 状态检查；
        2. clientMessageId 幂等检查；
        3. 同会话 running GenerationRun 并发检查；
        4. 读取 AIConfig、默认 LLM Profile 并解密 API Key；
        5. T1：保存 user Message、assistant 占位和 GenerationRun；
        6. 构建 system prompt + 最近已完成聊天上下文。

        返回两类结果：
        - ExistingGenerationResult：同一 clientMessageId 已存在，直接重放；
        - PreparedGeneration：新任务已经落库，并且 messages 已准备好，
          可以直接交给 LLMClient.complete() 或 LLMClient.stream()。

        对 SSE 来说，调用方必须在创建 StreamingResponse 之前执行本方法，
        这样参数错误、无默认模型、并发生成等仍然可以返回普通 4xx JSON。
        """
        content, client_message_id = self._validate_payload(payload)
        conversation = await self._get_sendable_conversation(
            conversation_id,
            user_id,
        )

        # 幂等命中时直接返回，不再查历史消息，也不调用模型。
        existing = await self._get_idempotent_result(
            conversation_id,
            client_message_id,
        )
        if existing is not None:
            return ExistingGenerationResult(result=existing)

        await self._ensure_no_running_generation(conversation_id)
        ai_config, profile, api_key = await self._resolve_generation_config(
            conversation_id,
            user_id,
        )

        # T1：先保存用户消息、assistant 占位和 GenerationRun。
        try:
            reservation = await self._reserve_generation(
                conversation=conversation,
                ai_config=ai_config,
                profile=profile,
                content=content,
                client_message_id=client_message_id,
            )
        except IntegrityError:
            # 并发请求可能同时通过前面的 _ensure_no_running_generation 查询，
            # 随后由数据库的“每会话一个 running”部分唯一索引拦住第二个请求。
            # 这里把数据库冲突还原成业务上的 40904，而不是让全局处理器返回 40901。
            await self.db.rollback()
            existing = await self._get_idempotent_result(
                conversation_id,
                client_message_id,
            )
            if existing is not None:
                return ExistingGenerationResult(result=existing)
            # 不是同一 clientMessageId 的冲突：再检查是否已有 running 任务。
            await self._ensure_no_running_generation(conversation_id)
            # 既不是幂等冲突也不是 running 冲突，说明是其他完整性错误，继续抛出。
            raise

        # 上下文构建属于准备阶段，失败时保留 T1 记录并标记 failed，
        # 同步和 SSE 都走同一套失败处理。
        try:
            messages = await self._build_messages(reservation)
        except AppError as exc:
            await self.mark_generation_failed(
                reservation,
                code=exc.code,
                message=exc.message,
            )
            raise self.persisted_error(exc, reservation) from exc
        except Exception as exc:
            logger.exception(
                "failed to build generation context conversation_id=%s generation_id=%s",
                reservation.conversation.id,
                reservation.generation_run.id,
            )
            await self.mark_generation_failed(
                reservation,
                code=ErrorCode.INTERNAL_ERROR,
                message="构建模型上下文失败",
            )
            raise self.internal_error(reservation) from exc

        # _build_messages() 的 SELECT 会让 SQLAlchemy autobegin 开启一个隐式
        # 只读事务。这里显式 commit 结束它，确保后续模型调用期间 Session
        # 不占用事务/连接；项目 Session 使用 expire_on_commit=False，
        # 已加载的 reservation 对象在 commit 后仍然可以直接读取。
        await self.db.commit()

        return PreparedGeneration(
            reservation=reservation,
            api_key=api_key,
            messages=messages,
        )

    @staticmethod
    def _validate_payload(payload: MessageCreate) -> tuple[str, str]:
        content = payload.content.strip()
        client_message_id = payload.client_message_id.strip()
        if not content:
            raise BusinessRuleError(
                "消息内容不能为空",
                code=ErrorCode.VALIDATION_ERROR,
            )
        if not client_message_id:
            raise BusinessRuleError(
                "clientMessageId 不能为空",
                code=ErrorCode.VALIDATION_ERROR,
            )
        return content, client_message_id

    async def _get_sendable_conversation(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> Conversation:
        conversation = await self.conversation_service.get_owned_conversation(
            user_id,
            conversation_id,
        )
        if conversation.status != "active":
            raise ConflictError(
                "当前会话不可发送消息",
                code=ErrorCode.PRECONDITION_FAILED,
            )
        return conversation

    async def _ensure_no_running_generation(self, conversation_id: UUID) -> None:
        result = await self.db.execute(
            select(GenerationRun.id)
            .where(
                GenerationRun.conversation_id == conversation_id,
                GenerationRun.status == "running",
            )
            .limit(1)
        )
        if result.scalar_one_or_none() is not None:
            raise ConflictError(
                "当前会话正在生成回复，请稍后重试",
                code=ErrorCode.MESSAGE_GENERATION_IN_PROGRESS,
            )

    async def _resolve_generation_config(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> tuple[AiConfigs, LLMProfile, str | None]:
        ai_config = await self.conversation_service.get_ai_config(conversation_id)
        profile = await self.llm_profiles_service.get_default_llm_profile(user_id)
        if profile is None:
            raise ConflictError(
                "尚未配置默认模型，请先前往设置页配置",
                code=ErrorCode.PRECONDITION_FAILED,
            )

        try:
            api_key = self.llm_profiles_service.decrypt_profile_api_key(profile)
        except ValueError as exc:
            raise ConflictError(
                "模型 API Key 无法解密，请重新保存模型配置",
                code=ErrorCode.PRECONDITION_FAILED,
            ) from exc

        return ai_config, profile, api_key

    async def _reserve_generation(
        self,
        *,
        conversation: Conversation,
        ai_config: AiConfigs,
        profile: LLMProfile,
        content: str,
        client_message_id: str,
    ) -> GenerationReservation:
        """T1：先保存用户消息、助手占位和 GenerationRun，再调用模型。"""
        now = utc_now()              # TIMESTAMPTZ 列
        now_naive = utc_now_naive()  # TIMESTAMP WITHOUT TIME ZONE 列

        try:
            user_message = Message(
                conversation_id=conversation.id,
                role=MessageRole.user,
                kind=MessageKind.chat,
                content=content,
                status=MessageStatus.completed,
                client_message_id=client_message_id,
                # messages 的时间列是 WITHOUT TIME ZONE。
                created_at=now_naive,
                updated_at=now_naive,
            )
            self.db.add(user_message)
            await self.db.flush()

            assistant_message = Message(
                conversation_id=conversation.id,
                role=MessageRole.assistant,
                kind=MessageKind.chat,
                content="",
                status=MessageStatus.pending,
                reply_to_message_id=user_message.id,
                created_at=now_naive,
                updated_at=now_naive,
            )
            self.db.add(assistant_message)
            await self.db.flush()

            generation_run = GenerationRun(
                conversation_id=conversation.id,
                user_message_id=user_message.id,
                assistant_message_id=assistant_message.id,
                llm_profile_id=profile.id,
                provider=profile.provider,
                model_name=profile.model_name,
                base_url_snapshot=profile.base_url,
                api_protocol=profile.api_protocol,
                config_version=ai_config.version,
                config_snapshot=self._config_snapshot(ai_config),
                llm_profile_snapshot=self._profile_snapshot(profile),
                status="running",
                started_at=now,
                created_at=now_naive,
                updated_at=now_naive,
            )
            self.db.add(generation_run)

            conversation.last_message_at = now
            conversation.updated_at = now_naive
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            raise

        return GenerationReservation(
            conversation=conversation,
            ai_config=ai_config,
            profile=profile,
            user_message=user_message,
            assistant_message=assistant_message,
            generation_run=generation_run,
        )

    async def _build_messages(
        self,
        reservation: GenerationReservation,
    ) -> list[LLMMessage]:
        """构建发送给模型的统一消息：system prompt + 最近已完成聊天。

        该方法由 prepare_generation() 内部调用，外部不需要单独调用，
        避免同步和 SSE 各自编排“准备”和“构建上下文”。
        """
        history = await self._load_context_messages(reservation.conversation.id)
        return [
            LLMMessage(
                role="system",
                content=self._build_system_prompt(reservation.ai_config),
            ),
            *history,
        ]

    async def complete_generation(
        self,
        reservation: GenerationReservation,
        result: LLMResult,
    ) -> MessageSendOut:
        """T2：模型成功后更新最终内容、用量、标题和会话时间。"""
        finished_at = utc_now()
        finished_at_naive = utc_now_naive()
        assistant_message = reservation.assistant_message
        generation_run = reservation.generation_run
        conversation = reservation.conversation

        try:
            assistant_message.content = result.content
            assistant_message.status = MessageStatus.completed
            assistant_message.updated_at = finished_at_naive

            generation_run.status = "succeeded"
            generation_run.input_tokens = result.input_tokens
            generation_run.output_tokens = result.output_tokens
            generation_run.finished_at = finished_at
            generation_run.updated_at = finished_at_naive

            conversation.last_message_at = finished_at
            conversation.updated_at = finished_at_naive

            await self._update_auto_title(
                conversation,
                generated_at=finished_at,
                updated_at=finished_at_naive,
            )

            await self.db.commit()
            await self.db.refresh(reservation.user_message)
            await self.db.refresh(assistant_message)
        except Exception:
            await self.db.rollback()
            raise

        return self.to_send_out(reservation)

    async def mark_generation_failed(
        self,
        reservation: GenerationReservation,
        *,
        code: int,
        message: str,
        partial_content: str | None = None,
    ) -> None:
        """模型失败时保存失败状态；用户消息和已经收到的部分回复始终保留。"""
        now = utc_now()
        now_naive = utc_now_naive()
        assistant_message = reservation.assistant_message
        generation_run = reservation.generation_run

        # 纯同步流程没有部分内容，保持原值即可；
        # SSE 中途失败时传入已经收到的文本，刷新页面也能看到失败前的部分回复。
        if partial_content is not None:
            assistant_message.content = partial_content
        assistant_message.status = MessageStatus.failed
        assistant_message.metadata_ = {
            "errorCode": int(code),
            "message": message,
        }
        assistant_message.updated_at = now_naive

        generation_run.status = "failed"
        generation_run.error_code = int(code)
        generation_run.error_message = message
        generation_run.finished_at = now
        generation_run.updated_at = now_naive

        reservation.conversation.last_message_at = now
        reservation.conversation.updated_at = now_naive
        await self.db.commit()
        await self.db.refresh(assistant_message)

    async def mark_generation_cancelled(
        self,
        reservation: GenerationReservation,
        *,
        partial_content: str,
    ) -> None:
        """客户端断开或停止 SSE 时保留已生成的部分内容。"""
        now = utc_now()
        now_naive = utc_now_naive()
        assistant_message = reservation.assistant_message
        generation_run = reservation.generation_run

        assistant_message.content = partial_content
        assistant_message.status = MessageStatus.cancelled
        assistant_message.updated_at = now_naive

        generation_run.status = "cancelled"
        generation_run.finished_at = now
        generation_run.updated_at = now_naive

        reservation.conversation.last_message_at = now
        reservation.conversation.updated_at = now_naive
        await self.db.commit()
        await self.db.refresh(assistant_message)

    @staticmethod
    def persisted_error(
        exc: AppError,
        reservation: GenerationReservation,
    ) -> AppError:
        """附加已落库 ID，让前端立即显示 failed 状态而不是重复消息。"""
        data = {
            **(exc.data if isinstance(exc.data, dict) else {}),
            "persisted": True,
            "userMessageId": str(reservation.user_message.id),
            "assistantMessageId": str(reservation.assistant_message.id),
            "generationId": str(reservation.generation_run.id),
        }
        return AppError(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            data=data,
            headers=exc.headers,
        )

    @staticmethod
    def internal_error(
        reservation: GenerationReservation,
        message: str = "模型回复生成失败，请稍后重试",
    ) -> AppError:
        return AppError(
            code=ErrorCode.INTERNAL_ERROR,
            message=message,
            status_code=500,
            data={
                "persisted": True,
                "userMessageId": str(reservation.user_message.id),
                "assistantMessageId": str(reservation.assistant_message.id),
                "generationId": str(reservation.generation_run.id),
            },
        )

    @staticmethod
    def to_send_out(reservation: GenerationReservation) -> MessageSendOut:
        return MessageSendOut(
            user_message=MessageOut.model_validate(reservation.user_message),
            assistant_message=MessageOut.model_validate(
                reservation.assistant_message
            ),
            generation_id=reservation.generation_run.id,
        )

    async def _get_idempotent_result(
        self,
        conversation_id: UUID,
        client_message_id: str,
    ) -> MessageSendOut | None:
        user_message = (
            await self.db.execute(
                select(Message).where(
                    Message.conversation_id == conversation_id,
                    Message.client_message_id == client_message_id,
                )
            )
        ).scalar_one_or_none()
        if user_message is None:
            return None

        run = (
            await self.db.execute(
                select(GenerationRun)
                .where(GenerationRun.user_message_id == user_message.id)
                .order_by(GenerationRun.started_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        # TODO 没有找到执行记录为什么说明客户端消息已存在？
        if run is None:
            raise ConflictError("该客户端消息已存在")
        if run.status == "running":
            raise ConflictError(
                "该消息正在生成中，请稍后重试",
                code=ErrorCode.MESSAGE_GENERATION_IN_PROGRESS,
            )

        assistant_message = await self.db.get(Message, run.assistant_message_id)
        if assistant_message is None:
            raise ConflictError("该消息的助手回复记录不存在")
        return MessageSendOut(
            user_message=MessageOut.model_validate(user_message),
            assistant_message=MessageOut.model_validate(assistant_message),
            generation_id=run.id,
        )

    async def _load_context_messages(self, conversation_id: UUID) -> list[LLMMessage]:
        rows = list(
            (
                await self.db.execute(
                    select(Message)
                    .where(
                        Message.conversation_id == conversation_id,
                        Message.status == MessageStatus.completed,
                        Message.role.in_([MessageRole.user, MessageRole.assistant]),
                        Message.kind.in_([MessageKind.greeting, MessageKind.chat]),
                    )
                    .order_by(Message.created_at.desc(), Message.id.desc())
                    .limit(CONTEXT_MESSAGE_LIMIT)
                )
            )
            .scalars()
            .all()
        )
        rows.reverse()
        return [
            LLMMessage(role=message.role.value, content=message.content)
            for message in rows
        ]

    @staticmethod
    def _build_system_prompt(ai_config: AiConfigs) -> str:
        parts = [
            ai_config.assistant_system_prompt.strip(),
            f"你的自称是：{ai_config.ai_name}。",
            f"称呼用户为：{ai_config.user_name}。",
            f"语气要求：{ai_config.tone_text}",
            f"回复尽量控制在 {ai_config.max_reply_len} 个中文字符以内。",
        ]
        return "\n".join(part for part in parts if part)

    @staticmethod
    def _config_snapshot(ai_config: AiConfigs) -> dict:
        return {
            "id": str(ai_config.id),
            "conversationId": str(ai_config.conversation_id),
            "aiName": ai_config.ai_name,
            "userName": ai_config.user_name,
            "toneTemplateId": (
                str(ai_config.tone_template_id)
                if ai_config.tone_template_id is not None
                else None
            ),
            "toneKey": ai_config.tone_key,
            "toneText": ai_config.tone_text,
            "maxReplyLen": ai_config.max_reply_len,
            "assistantSystemPrompt": ai_config.assistant_system_prompt,
            "assistantPresetVersion": ai_config.assistant_preset_version,
            "version": ai_config.version,
        }

    @staticmethod
    def _profile_snapshot(profile: LLMProfile) -> dict:
        return {
            "id": str(profile.id),
            "provider": profile.provider,
            "apiProtocol": profile.api_protocol,
            "baseUrl": profile.base_url,
            "model": profile.model_name,
            "timeoutSeconds": profile.timeout_seconds,
            "temperature": profile.temperature,
            "maxOutputTokens": profile.max_output_tokens,
        }

    async def _update_auto_title(
        self,
        conversation: Conversation,
        *,
        generated_at: datetime,
        updated_at: datetime,
    ) -> None:
        if (
            conversation.title_source != "default"
            or conversation.title_generated_at is not None
        ):
            return

        first_user_content = await self.db.scalar(
            select(Message.content)
            .where(
                Message.conversation_id == conversation.id,
                Message.role == MessageRole.user,
                Message.kind == MessageKind.chat,
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(1)
        )
        if not first_user_content:
            return

        title = make_conversation_title(first_user_content)
        result = await self.db.execute(
            update(Conversation)
            .where(
                Conversation.id == conversation.id,
                Conversation.title_source == "default",
                Conversation.title_generated_at.is_(None),
            )
            .values(
                title=title,
                title_source="auto",
                title_generated_at=generated_at,
                updated_at=updated_at,
            )
        )
        if result.rowcount and result.rowcount > 0:
            conversation.title = title
            conversation.title_source = "auto"
            conversation.title_generated_at = generated_at
