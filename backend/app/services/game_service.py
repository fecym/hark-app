"""小游戏业务服务。

第一版采用固定题库，不调用大模型：
- GamePrompt：全局题库；
- GameSession：一个会话中的一局游戏；
- GameRound：一局中的每一道题；
- Message：展示时间线，真正计分状态以 GameSession / GameRound 为准。

所有状态变更都在事务中完成，特别是答题会锁住 GameSession，
防止两个并发请求给同一道题重复加分。
"""

import random
import re
import unicodedata
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import ErrorCode
from app.core.exceptions import BusinessRuleError, ConflictError, ResourceNotFoundError
from app.models import (
    Conversation,
    GamePrompt,
    GameRound,
    GameSession,
    GenerationRun,
    Message,
)
from app.models.game import GameRoundStatus, GameSessionStatus
from app.models.message import MessageKind, MessageRole, MessageStatus
from app.schemas.game import (
    GameActiveOut,
    GameAnswerInput,
    GameAnswerOut,
    GameEndOut,
    GameHintOut,
    GameRoundOut,
    GameSessionOut,
    GameStartInput,
    GameStartOut,
)
from app.schemas.message import MessageOut
from app.services.conversation_service import ConversationService
from app.utils.time import utc_now

DEFAULT_TOTAL_ROUNDS = 5
SCORE_PER_CORRECT = 10

# 答案比较时去掉常见空白和标点，避免“月亮。”和“月亮”被判错。
_ANSWER_NOISE = re.compile(r"[\s，。！？、；：,.!?;:\"'“”‘’（）()《》<>【】\[\]…—\-]+")


def normalize_answer(text: str) -> str:
    """把用户答案和标准答案归一化后再比较。"""
    normalized = unicodedata.normalize("NFKC", text).strip().lower()
    return _ANSWER_NOISE.sub("", normalized)


class GameService:
    """负责小游戏的开始、恢复、提示、判题和结束。"""

    def __init__(
        self,
        db: AsyncSession,
        conversation_service: ConversationService,
    ) -> None:
        self.db = db
        self.conversation_service = conversation_service

    # ------------------------------------------------------------------
    # 查询当前 active 游戏
    # ------------------------------------------------------------------
    async def get_active_game(
        self,
        user_id: UUID,
        conversation_id: UUID,
    ) -> GameActiveOut | None:
        """查询当前会话的 active 游戏，没有时返回 None。"""
        await self.conversation_service.get_owned_conversation(
            user_id,
            conversation_id,
        )
        session = await self._get_active_session(conversation_id)
        if session is None:
            return None

        current_round = await self._get_current_round(session)
        return GameActiveOut(
            game_session=GameSessionOut.model_validate(session),
            current_round=(
                GameRoundOut.model_validate(current_round) if current_round is not None else None
            ),
        )

    # ------------------------------------------------------------------
    # 开始游戏
    # ------------------------------------------------------------------
    async def start_game(
        self,
        user_id: UUID,
        conversation_id: UUID,
        payload: GameStartInput,
    ) -> GameStartOut:
        """为会话创建一局游戏。"""
        conversation = await self.conversation_service.get_owned_conversation(
            user_id,
            conversation_id,
        )
        if conversation.status != "active":
            raise ConflictError(
                "当前会话不可开始游戏",
                code=ErrorCode.PRECONDITION_FAILED,
            )

        await self._ensure_no_running_generation(conversation_id)

        # 同一会话已有 active 游戏：同类型直接返回现有游戏，避免重复创建。
        active_session = await self._get_active_session(conversation_id)
        if active_session is not None:
            if active_session.game_type != payload.game_type.value:
                raise ConflictError(
                    "当前会话已有进行中的游戏，请先结束后再开始新游戏",
                    code=ErrorCode.PRECONDITION_FAILED,
                )
            current_round = await self._get_current_round(active_session)
            return GameStartOut(
                game_session=GameSessionOut.model_validate(active_session),
                current_round=(
                    GameRoundOut.model_validate(current_round)
                    if current_round is not None
                    else None
                ),
                messages=[],
            )

        prompts = await self._load_active_prompts(payload.game_type.value)
        if len(prompts) < DEFAULT_TOTAL_ROUNDS:
            raise ConflictError(
                "当前游戏类型的题库不足，请联系维护人员补充题库",
                code=ErrorCode.PRECONDITION_FAILED,
            )

        now = utc_now()
        session = GameSession(
            conversation_id=conversation.id,
            game_type=payload.game_type.value,
            status=GameSessionStatus.active.value,
            score=0,
            correct_count=0,
            total_rounds=DEFAULT_TOTAL_ROUNDS,
            streak=0,
            max_streak=0,
            current_round_no=1,
            started_at=now,
        )

        # 注意：try 必须包住 flush()，不能只包住 commit()。
        # 部分唯一索引会在 flush 执行 INSERT 时就抛 IntegrityError，
        # 如果等到 commit 才 catch，重复开始游戏就会直接落到全局 500/409 处理。
        try:
            self.db.add(session)
            await self.db.flush()

            first_prompt = random.choice(prompts)
            first_round = self._build_round(
                session=session,
                conversation_id=conversation.id,
                prompt=first_prompt,
                round_no=1,
            )
            self.db.add(first_round)
            await self.db.flush()

            question_message = self._add_message(
                conversation_id=conversation.id,
                session=session,
                round_id=first_round.id,
                role=MessageRole.assistant,
                kind=MessageKind.game_question,
                content=first_round.prompt_text,
                metadata={
                    "gameSessionId": str(session.id),
                    "gameRoundId": str(first_round.id),
                    "roundNo": first_round.round_no,
                },
            )
            conversation.last_message_at = now
            await self.db.commit()
        except IntegrityError:
            # 两个请求同时启动游戏时，数据库部分唯一索引会拦住第二个。
            await self.db.rollback()
            active_session = await self._get_active_session(conversation_id)
            if active_session is not None:
                if active_session.game_type == payload.game_type.value:
                    current_round = await self._get_current_round(active_session)
                    return GameStartOut(
                        game_session=GameSessionOut.model_validate(active_session),
                        current_round=(
                            GameRoundOut.model_validate(current_round)
                            if current_round is not None
                            else None
                        ),
                        messages=[],
                    )
                raise ConflictError(
                    "当前会话已有进行中的游戏，请先结束后再开始新游戏",
                    code=ErrorCode.PRECONDITION_FAILED,
                )
            # 不是并发创建 active 游戏导致的冲突，继续交给全局异常处理。
            raise

        return GameStartOut(
            game_session=GameSessionOut.model_validate(session),
            current_round=GameRoundOut.model_validate(first_round),
            messages=[MessageOut.model_validate(question_message)],
        )

    # ------------------------------------------------------------------
    # 请求提示
    # ------------------------------------------------------------------
    async def request_hint(
        self,
        user_id: UUID,
        game_session_id: UUID,
    ) -> GameHintOut:
        """请求当前题目的提示；同一题重复请求不重复创建消息。"""
        session = await self._get_owned_session(
            user_id,
            game_session_id,
            for_update=True,
        )
        self._ensure_active(session)
        round_obj = await self._get_current_round(session)
        if round_obj is None:
            raise ResourceNotFoundError("当前游戏轮次不存在")
        if round_obj.status != GameRoundStatus.asking.value:
            raise ConflictError(
                "当前题目已经结束，不能继续请求提示",
                code=ErrorCode.PRECONDITION_FAILED,
            )

        hint_text = round_obj.hint_text or "这道题暂时没有提示。"

        # 已使用提示：返回已有提示消息，保证幂等。
        if round_obj.hint_used:
            hint_message = await self.db.scalar(
                select(Message)
                .where(
                    Message.game_round_id == round_obj.id,
                    Message.kind == MessageKind.game_hint,
                )
                .order_by(Message.created_at.asc())
                .limit(1)
            )
            return GameHintOut(
                hint_text=hint_text,
                game_session=GameSessionOut.model_validate(session),
                current_round=GameRoundOut.model_validate(round_obj),
                messages=(
                    [MessageOut.model_validate(hint_message)] if hint_message is not None else []
                ),
            )

        round_obj.hint_used = True
        hint_message = self._add_message(
            conversation_id=session.conversation_id,
            session=session,
            round_id=round_obj.id,
            role=MessageRole.assistant,
            kind=MessageKind.game_hint,
            content=hint_text,
            metadata={
                "gameSessionId": str(session.id),
                "gameRoundId": str(round_obj.id),
                "roundNo": round_obj.round_no,
            },
        )
        await self.db.commit()

        return GameHintOut(
            hint_text=hint_text,
            game_session=GameSessionOut.model_validate(session),
            current_round=GameRoundOut.model_validate(round_obj),
            messages=[MessageOut.model_validate(hint_message)],
        )

    # ------------------------------------------------------------------
    # 提交答案
    # ------------------------------------------------------------------
    async def submit_answer(
        self,
        user_id: UUID,
        game_session_id: UUID,
        payload: GameAnswerInput,
    ) -> GameAnswerOut:
        """判题、更新得分并推进到下一题/结束本局。"""
        session = await self._get_owned_session(
            user_id,
            game_session_id,
            for_update=True,
        )

        # 先清理首尾空白，再做幂等检查和判题；后续写入统一使用清理后的值。
        client_message_id = payload.client_message_id.strip()
        answer = payload.answer.strip()
        if not client_message_id:
            raise BusinessRuleError("clientMessageId 不能为空")
        if not answer:
            raise BusinessRuleError("答案不能为空")

        # 先做幂等检查：同一个 clientMessageId 不重复判题、不重复加分。
        existing_round = await self._find_round_by_client_message_id(
            session.id,
            client_message_id,
        )
        if existing_round is not None and existing_round.status == "answered":
            return await self._build_existing_answer_result(
                session,
                existing_round,
            )

        self._ensure_active(session)
        current_round = await self._get_current_round(session)
        if current_round is None:
            raise ResourceNotFoundError("当前游戏轮次不存在")
        if current_round.status != GameRoundStatus.asking.value:
            raise ConflictError(
                "当前题目已经回答过了",
                code=ErrorCode.PRECONDITION_FAILED,
            )

        # 前端带 roundId 时，确保提交的是当前正在显示的题目。
        if payload.round_id is not None and payload.round_id != current_round.id:
            raise ConflictError(
                "题目已经发生变化，请刷新后重试",
                code=ErrorCode.PRECONDITION_FAILED,
            )

        is_correct = self._is_correct_answer(current_round, answer)
        now = utc_now()

        current_round.user_answer = answer
        current_round.client_message_id = client_message_id
        current_round.is_correct = is_correct
        current_round.status = GameRoundStatus.answered.value
        current_round.answered_at = now

        if is_correct:
            session.score += SCORE_PER_CORRECT
            session.correct_count += 1
            session.streak += 1
            session.max_streak = max(session.max_streak, session.streak)
        else:
            session.streak = 0

        answer_message = self._add_message(
            conversation_id=session.conversation_id,
            session=session,
            round_id=current_round.id,
            role=MessageRole.user,
            kind=MessageKind.game_answer,
            content=answer,
            client_message_id=client_message_id,
            metadata={
                "gameSessionId": str(session.id),
                "gameRoundId": str(current_round.id),
                "roundNo": current_round.round_no,
                "isCorrect": is_correct,
                "correctAnswer": current_round.answer_text,
            },
        )
        result_text = (
            f"答对了！答案是「{current_round.answer_text}」。"
            if is_correct
            else f"这题没答对，正确答案是「{current_round.answer_text}」。"
        )
        result_message = self._add_message(
            conversation_id=session.conversation_id,
            session=session,
            round_id=current_round.id,
            role=MessageRole.assistant,
            kind=MessageKind.game_result,
            content=result_text,
            metadata={
                "gameSessionId": str(session.id),
                "gameRoundId": str(current_round.id),
                "roundNo": current_round.round_no,
                "isCorrect": is_correct,
                "correctAnswer": current_round.answer_text,
            },
        )

        next_round: GameRound | None = None
        question_message: Message | None = None
        summary_message: Message | None = None

        if current_round.round_no < session.total_rounds:
            next_prompt = await self._pick_next_prompt(session)
            next_round = self._build_round(
                session=session,
                conversation_id=session.conversation_id,
                prompt=next_prompt,
                round_no=current_round.round_no + 1,
            )
            self.db.add(next_round)
            await self.db.flush()
            session.current_round_no = next_round.round_no
            question_message = self._add_message(
                conversation_id=session.conversation_id,
                session=session,
                round_id=next_round.id,
                role=MessageRole.assistant,
                kind=MessageKind.game_question,
                content=next_round.prompt_text,
                metadata={
                    "gameSessionId": str(session.id),
                    "gameRoundId": str(next_round.id),
                    "roundNo": next_round.round_no,
                },
            )
        else:
            session.status = GameSessionStatus.completed.value
            session.ended_at = now
            session.current_round_no = session.total_rounds
            summary_message = self._add_summary_message(session)

        conversation = await self.db.get(Conversation, session.conversation_id)
        if conversation is not None:
            conversation.last_message_at = now

        try:
            await self.db.commit()
        except IntegrityError:
            # 并发重试同一 clientMessageId 时，唯一约束会拦住后提交者。
            await self.db.rollback()
            session = await self._get_owned_session(
                user_id,
                game_session_id,
                for_update=True,
            )
            existing_round = await self._find_round_by_client_message_id(
                session.id,
                client_message_id,
            )
            if existing_round is not None:
                return await self._build_existing_answer_result(
                    session,
                    existing_round,
                )
            raise

        messages = [answer_message, result_message]
        if question_message is not None:
            messages.append(question_message)
        if summary_message is not None:
            messages.append(summary_message)

        return GameAnswerOut(
            is_correct=is_correct,
            correct_answer=current_round.answer_text,
            game_session=GameSessionOut.model_validate(session),
            next_round=(
                GameRoundOut.model_validate(next_round) if next_round is not None else None
            ),
            messages=[MessageOut.model_validate(message) for message in messages],
        )

    # ------------------------------------------------------------------
    # 结束/退出游戏
    # ------------------------------------------------------------------
    async def end_game(
        self,
        user_id: UUID,
        game_session_id: UUID,
    ) -> GameEndOut:
        """主动退出当前游戏；重复结束保持幂等。"""
        session = await self._get_owned_session(
            user_id,
            game_session_id,
            for_update=True,
        )
        current_round = await self._get_current_round(session)

        if session.status != GameSessionStatus.active.value:
            existing_summary = await self._get_summary_message(session.id)
            return GameEndOut(
                game_session=GameSessionOut.model_validate(session),
                current_round=(
                    GameRoundOut.model_validate(current_round)
                    if current_round is not None
                    else None
                ),
                messages=(
                    [MessageOut.model_validate(existing_summary)]
                    if existing_summary is not None
                    else []
                ),
            )

        now = utc_now()
        session.status = GameSessionStatus.abandoned.value
        session.ended_at = now
        summary_message = self._add_summary_message(session, prefix="本局已退出：")

        conversation = await self.db.get(Conversation, session.conversation_id)
        if conversation is not None:
            conversation.last_message_at = now

        await self.db.commit()
        return GameEndOut(
            game_session=GameSessionOut.model_validate(session),
            current_round=(
                GameRoundOut.model_validate(current_round) if current_round is not None else None
            ),
            messages=[MessageOut.model_validate(summary_message)],
        )

    # ------------------------------------------------------------------
    # 数据查询和构造辅助方法
    # ------------------------------------------------------------------
    async def _get_active_session(self, conversation_id: UUID) -> GameSession | None:
        return await self.db.scalar(
            select(GameSession)
            .where(
                GameSession.conversation_id == conversation_id,
                GameSession.status == GameSessionStatus.active.value,
            )
            .order_by(GameSession.started_at.desc())
            .limit(1)
        )

    async def _get_owned_session(
        self,
        user_id: UUID,
        game_session_id: UUID,
        *,
        for_update: bool = False,
    ) -> GameSession:
        query = (
            select(GameSession)
            .join(Conversation, GameSession.conversation_id == Conversation.id)
            .where(
                GameSession.id == game_session_id,
                Conversation.user_id == user_id,
            )
        )
        if for_update:
            query = query.with_for_update()
        session = (await self.db.execute(query)).scalar_one_or_none()
        if session is None:
            raise ResourceNotFoundError("游戏不存在")
        return session

    async def _get_current_round(self, session: GameSession) -> GameRound | None:
        return await self.db.scalar(
            select(GameRound).where(
                GameRound.game_session_id == session.id,
                GameRound.round_no == session.current_round_no,
            )
        )

    async def _get_summary_message(self, session_id: UUID) -> Message | None:
        return await self.db.scalar(
            select(Message)
            .where(
                Message.game_session_id == session_id,
                Message.kind == MessageKind.game_summary,
            )
            .order_by(Message.created_at.desc())
            .limit(1)
        )

    async def _find_round_by_client_message_id(
        self,
        session_id: UUID,
        client_message_id: str,
    ) -> GameRound | None:
        return await self.db.scalar(
            select(GameRound).where(
                GameRound.game_session_id == session_id,
                GameRound.client_message_id == client_message_id,
            )
        )

    async def _load_active_prompts(self, game_type: str) -> list[GamePrompt]:
        result = await self.db.execute(
            select(GamePrompt)
            .where(
                GamePrompt.game_type == game_type,
                GamePrompt.is_active.is_(True),
            )
            .order_by(GamePrompt.sort_order.asc(), GamePrompt.id.asc())
        )
        return list(result.scalars().all())

    async def _pick_next_prompt(self, session: GameSession) -> GamePrompt:
        used_ids = set(
            (
                await self.db.execute(
                    select(GameRound.prompt_id).where(
                        GameRound.game_session_id == session.id,
                        GameRound.prompt_id.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        candidates = [
            prompt
            for prompt in await self._load_active_prompts(session.game_type)
            if prompt.id not in used_ids
        ]
        if not candidates:
            raise ConflictError(
                "题库中的题目已经用完，请补充题库",
                code=ErrorCode.PRECONDITION_FAILED,
            )
        return random.choice(candidates)

    async def _ensure_no_running_generation(self, conversation_id: UUID) -> None:
        running = await self.db.scalar(
            select(GenerationRun.id)
            .where(
                GenerationRun.conversation_id == conversation_id,
                GenerationRun.status == "running",
            )
            .limit(1)
        )
        if running is not None:
            raise ConflictError(
                "当前会话正在生成回复，请稍后开始游戏",
                code=ErrorCode.PRECONDITION_FAILED,
            )

    @staticmethod
    def _ensure_active(session: GameSession) -> None:
        if session.status != GameSessionStatus.active.value:
            raise ConflictError(
                "当前游戏已经结束",
                code=ErrorCode.PRECONDITION_FAILED,
            )

    @staticmethod
    def _build_round(
        *,
        session: GameSession,
        conversation_id: UUID,
        prompt: GamePrompt,
        round_no: int,
    ) -> GameRound:
        return GameRound(
            game_session_id=session.id,
            conversation_id=conversation_id,
            round_no=round_no,
            prompt_id=prompt.id,
            prompt_text=prompt.prompt_text,
            answer_text=prompt.answer_text,
            answer_aliases=prompt.answer_aliases,
            hint_text=prompt.hint_text,
            status=GameRoundStatus.asking.value,
            hint_used=False,
        )

    def _add_message(
        self,
        *,
        conversation_id: UUID,
        session: GameSession,
        round_id: UUID | None,
        role: MessageRole,
        kind: MessageKind,
        content: str,
        client_message_id: str | None = None,
        metadata: dict | None = None,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            game_session_id=session.id,
            game_round_id=round_id,
            role=role,
            kind=kind,
            content=content,
            status=MessageStatus.completed,
            client_message_id=client_message_id,
            metadata_=metadata,
        )
        self.db.add(message)
        return message

    @staticmethod
    def _is_correct_answer(round_obj: GameRound, answer: str) -> bool:
        normalized = normalize_answer(answer)
        accepted = [round_obj.answer_text, *(round_obj.answer_aliases or [])]
        return any(normalize_answer(item) == normalized for item in accepted)

    def _add_summary_message(
        self,
        session: GameSession,
        *,
        prefix: str = "本局结束：",
    ) -> Message:
        content = (
            f"{prefix}答对 {session.correct_count}/{session.total_rounds} 题，"
            f"得分 {session.score}，最高连对 {session.max_streak} 连对。"
        )
        return self._add_message(
            conversation_id=session.conversation_id,
            session=session,
            round_id=None,
            role=MessageRole.assistant,
            kind=MessageKind.game_summary,
            content=content,
            metadata={
                "gameSessionId": str(session.id),
                "score": session.score,
                "correctCount": session.correct_count,
                "totalRounds": session.total_rounds,
                "maxStreak": session.max_streak,
            },
        )

    async def _build_existing_answer_result(
        self,
        session: GameSession,
        existing_round: GameRound,
    ) -> GameAnswerOut:
        """幂等重试时返回原答案结果和当前游戏状态，不重复计分。"""
        next_round: GameRound | None = None
        # 只有当本局仍在进行，并且当前轮次已经推进到下一题时，才返回 nextRound。
        # 已经 completed/abandoned 的局不再返回下一题。
        if session.status == GameSessionStatus.active.value:
            current_round = await self._get_current_round(session)
            if current_round is not None and current_round.id != existing_round.id:
                next_round = current_round

        messages = list(
            (
                await self.db.execute(
                    select(Message)
                    .where(Message.game_session_id == session.id)
                    .order_by(Message.created_at.asc(), Message.id.asc())
                )
            )
            .scalars()
            .all()
        )
        return GameAnswerOut(
            is_correct=bool(existing_round.is_correct),
            correct_answer=existing_round.answer_text,
            game_session=GameSessionOut.model_validate(session),
            next_round=(
                GameRoundOut.model_validate(next_round) if next_round is not None else None
            ),
            messages=[MessageOut.model_validate(message) for message in messages],
        )
