from sqlalchemy import func, select, tuple_, update

from app.core.error_codes import ErrorCode
from app.core.exceptions import BusinessRuleError, ResourceNotFoundError
from app.models import AiConfigs, AssistantPreset, Conversation, Message
from app.models.message import MessageKind, MessageRole, MessageStatus
from app.schemas.ai_config import AIConfigOut
from app.schemas.conversation import (
    ConversationBaseOut,
    ConversationCreate,
    ConversationOut,
    ConversationSummaryOut,
)
from app.schemas.message import MessageOut
from app.utils.time import utc_now, utc_now_naive

# 新建会话
#   -> 用户选择助手
#   -> 开启事务
#       1. 创建 Conversation
#          初始 title = AssistantPreset.name
#          title_source = default
#       2. flush 获取 conversation.id
#       3. 创建 AIConfig
#          - AssistantPreset 默认人格
#          - 默认 ToneTemplate
#          - version = 1
#       4. 创建 greeting Message
#       5. 更新 last_message_at
#   -> commit
#   -> 返回 Conversation + AIConfig + greeting
#
# 用户发送第一条消息
#   -> 保存 user Message
#   -> 判断 title_source
#       - default：根据第一条用户消息生成正式标题
#       - user：用户手动改过标题，不自动覆盖
#       - auto：已经生成过，不重复生成
#   -> 返回 AI 回复


# 标题更新流程
# 创建会话：
#   title = assistant.name
#   title_source = default
#   title_generated_at = null
#   在同一个事务内创建 Conversation + AIConfig + greeting
#
# 用户提前修改标题：
#   title_source = user
#   后续永不自动生成
#
# 用户第一次提问且没有提前改名：
#   保存用户消息
#   生成 AI 回复
#   根据第一条用户消息生成标题
#   条件更新 title_source = auto
#   title_generated_at = now
#
# 之后：
#   title_source = auto
#   或 title_generated_at 有值
#   不再自动修改标题


class ConversationService:
    def __init__(self, db, assistant_service, tone_service):
        self.db = db
        self.assistant_service = assistant_service
        self.tone_service = tone_service

    # 我们业务是不先进行会话：而是创建会话 -> 选择助手 -> 事务 [ 创建会话 -> 创建 ai 配置(组装助手和默认 tone) ] -> 给用户打招呼 -> 生成默认标题，用户开始询问消息后生成新的标题

    async def create_conversation(self, payload: ConversationCreate, user_id):
        assistant_data = await self.assistant_service.get_assistant_by_key(payload.assistant_key)
        tone_data = await self.tone_service.get_tone_by_key(assistant_data.default_tone_key, user_id)

        # 注意：Conversation/AiConfigs/greeting 的 created_at 是 WITHOUT TIME ZONE，
        # 而 Conversation.last_message_at 是 WITH TIME ZONE，必须分别使用不同时间值。
        now = utc_now()
        now_naive = utc_now_naive()

        try:
            conversation = Conversation(
                title=payload.title or assistant_data.name,
                title_source="user" if payload.title else "default",
                title_generated_at=None,
                user_id=user_id,
                status='active',
                assistant_preset_id=assistant_data.id,
                created_at=now_naive,
                updated_at=now_naive,
            )
            self.db.add(conversation)

            # 执行 INSERT，但暂不 commit，此时 conversation.id 已经有值
            await self.db.flush()
            ai_configs = AiConfigs(
                conversation_id=conversation.id,
                assistant_preset_version=assistant_data.version,
                assistant_system_prompt=assistant_data.system_prompt,
                ai_name=assistant_data.default_ai_name,
                user_name=assistant_data.default_user_name,
                tone_template_id=tone_data.id if tone_data else None,
                tone_key=assistant_data.default_tone_key,
                tone_text=tone_data.description if tone_data else assistant_data.default_tone_text,
                max_reply_len=assistant_data.default_max_reply_len,
                version=1,
                created_at=now_naive,
                updated_at=now_naive,
            )
            self.db.add(ai_configs)

            greeting = Message(
                conversation_id=conversation.id,
                role=MessageRole.assistant,
                kind=MessageKind.greeting,
                content=assistant_data.greeting,
                status=MessageStatus.completed,
                created_at=now_naive,
                updated_at=now_naive,
            )
            self.db.add(greeting)
            await self.db.flush()  # 回填 greeting.created_at
            # last_message_at 是 TIMESTAMPTZ，接收带 UTC 时区的时间。
            conversation.last_message_at = now

            await self.db.commit()
            await self.db.refresh(conversation)
            base = ConversationBaseOut.model_validate(conversation)
            return ConversationOut(
                # 不要把 ORM 整个塞进去，显式挑字段，或用 model_validate
                # **ConversationOut.model_validate(conversation).model_dump(by_alias=False),
                **base.model_dump(by_alias=False),  # snake_case，populate_by_name 能接
                ai_config=AIConfigOut.model_validate(ai_configs),
                messages=[MessageOut.model_validate(greeting)],
            ).model_dump(by_alias=True, mode="json")
        except Exception:
            await self.db.rollback()
            raise

    async def update_conversation(self, conversation_id, user_id, payload):
        query = select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id)
        result = await self.db.execute(query)
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise ResourceNotFoundError("会话不存在")

        fields = payload.model_fields_set
        if "title" in fields and payload.title is not None:
            conversation.title = payload.title
            conversation.title_source = "user"
        if "status" in fields and payload.status is not None:
            conversation.status = payload.status
        await self.db.commit()
        await self.db.refresh(conversation)
        return ConversationBaseOut.model_validate(conversation)

    async def delete_conversation(self, user_id, conversation_id):
        query = select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id)
        result = await self.db.execute(query)
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise ResourceNotFoundError("会话不存在")

        stmt = update(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id).values(status='deleted', deleted_at=func.now())
        res = await self.db.execute(stmt)
        await self.db.commit()
        return res.rowcount > 0

    async def get_list(
        self,
        user_id,
        *,
        limit: int = 50,
        offset: int = 0,
        status: str = 'active',
    ) -> list[ConversationSummaryOut]:
        """查询会话列表，补齐助手 key 和最近一条消息预览。"""
        # 相关子查询：取每个会话最近一条消息的内容作为列表预览。
        # 消息按 created_at + id 倒序，和消息历史接口的排序规则保持一致。
        latest_message_content = (
            select(Message.content)
            .where(Message.conversation_id == Conversation.id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
            .correlate(Conversation)
            .scalar_subquery()
        )

        stmt = (
            select(
                Conversation,
                AssistantPreset.key.label('assistant_key'),
                latest_message_content.label('message_preview'),
            )
            .join(AssistantPreset, Conversation.assistant_preset_id == AssistantPreset.id)
            .where(
                Conversation.user_id == user_id,
                Conversation.status == status,
            )
            # 有最近消息的会话排前面；同一时间按 updated_at 和 id 稳定排序，
            # 避免前端点击会话时列表位置随机变化。
            .order_by(
                Conversation.last_message_at.is_(None).asc(),
                Conversation.last_message_at.desc(),
                Conversation.updated_at.desc(),
                Conversation.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
        rows = (await self.db.execute(stmt)).all()

        summaries: list[ConversationSummaryOut] = []
        for conversation, assistant_key, message_preview in rows:
            summaries.append(
                ConversationSummaryOut(
                    id=conversation.id,
                    title=conversation.title or '',
                    assistant_key=assistant_key,
                    status=conversation.status,
                    title_source=conversation.title_source,
                    title_generated_at=conversation.title_generated_at,
                    last_message_at=conversation.last_message_at,
                    message_preview=(
                        str(message_preview)[:80]
                        if message_preview is not None
                        else None
                    ),
                    created_at=conversation.created_at,
                    updated_at=conversation.updated_at,
                )
            )
        return summaries

    async def get_count(self, user_id, *, status: str = 'active') -> int:
        """统计当前用户指定状态的会话总数。

        注意：COUNT 查询不能被分页 offset/limit 截断，否则第 2 页的 total
        会变成 None 或 0。分页只作用于 get_list() 的查询。
        """
        stmt = (
            select(func.count())
            .select_from(Conversation)
            .where(
                Conversation.user_id == user_id,
                Conversation.status == status,
            )
        )
        result = await self.db.execute(stmt)
        return int(result.scalar_one() or 0)

    async def get_owned_conversation(
        self,
        user_id,
        conversation_id,
    ) -> Conversation:
        query = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
        result = (await self.db.execute(query)).scalar_one_or_none()
        if result is None:
            raise ResourceNotFoundError("会话不存在")
        return result

    async def get_ai_config(self, conversation_id) -> AiConfigs:
        query = select(AiConfigs).where(
            AiConfigs.conversation_id == conversation_id
        )
        ai_config = (await self.db.execute(query)).scalar_one_or_none()
        if ai_config is None:
            raise ResourceNotFoundError("会话 AI 配置不存在")
        return ai_config

    async def get_conversation_by_id(self, user_id, conversation_id):
        conversation = await self.get_owned_conversation(user_id, conversation_id)
        ai_config = await self.get_ai_config(conversation_id)

        return ConversationOut(
            **ConversationBaseOut.model_validate(conversation).model_dump(by_alias=False),
            ai_config=AIConfigOut.model_validate(ai_config),
        ).model_dump(by_alias=True, mode="json")

    async def get_messages_by_conversation_id(self, conversation_id, cursor, limit):
        # MessageHistoryList
        # cursor 使用消息 id
        query = select(Message).where(Message.conversation_id == conversation_id).order_by(
            Message.created_at.desc(), Message.id.desc()
        ).limit(limit + 1)

        if cursor:
            cursor_msg = await self.db.get(Message, cursor)
            if not cursor_msg or cursor_msg.conversation_id != conversation_id:
                raise BusinessRuleError(
                    "无效的分页游标",
                    code=ErrorCode.INVALID_CURSOR,
                )

            query = query.where(tuple_(Message.created_at, Message.id) < (cursor_msg.created_at, cursor_msg.id))

        rows = (await self.db.execute(query)).scalars().all()
        has_more = len(rows) > limit
        items = [MessageOut.model_validate(msg) for msg in rows[:limit]]
        return {
            "hasMore": has_more,
            "list": items,
            "cursor": rows[-1].id if has_more else None,
        }

    async def update_conversation_ai_config(self, payload, conversation_id):
        stmt = select(AiConfigs).where(AiConfigs.conversation_id == conversation_id)
        ai_configs = (await self.db.execute(stmt)).scalar_one_or_none()
        if not ai_configs:
            raise ResourceNotFoundError("会话 AI 配置不存在")

        for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
            setattr(ai_configs, key, value)
        await self.db.commit()
        await self.db.refresh(ai_configs)
        return AIConfigOut.model_validate(ai_configs)
