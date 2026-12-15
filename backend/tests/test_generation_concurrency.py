import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models import AssistantPreset, Conversation, GenerationRun, Message, User
from app.models.message import MessageKind, MessageRole, MessageStatus
from tests.conftest import TEST_DATABASE_URL


async def _verify_running_generation_index() -> None:
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    now_naive = datetime.now(UTC).replace(tzinfo=None)
    now_aware = datetime.now(UTC)

    try:
        async with session_factory() as db:
            preset = await db.scalar(select(AssistantPreset).limit(1))
            assert preset is not None

            user = User(
                email=f"generation-index-{uuid4()}@example.com",
                display_name="生成索引测试",
                password="not-used",
            )
            db.add(user)
            await db.flush()

            conversation = Conversation(
                user_id=user.id,
                assistant_preset_id=preset.id,
                title="并发生成测试",
                status="active",
                title_source="default",
                created_at=now_naive,
                updated_at=now_naive,
            )
            db.add(conversation)
            await db.flush()
            conversation_id = conversation.id

            async def add_messages() -> tuple[UUID, UUID]:
                user_message = Message(
                    conversation_id=conversation_id,
                    role=MessageRole.user,
                    kind=MessageKind.chat,
                    content="你好",
                    status=MessageStatus.completed,
                    created_at=now_naive,
                    updated_at=now_naive,
                )
                db.add(user_message)
                await db.flush()

                assistant_message = Message(
                    conversation_id=conversation_id,
                    role=MessageRole.assistant,
                    kind=MessageKind.chat,
                    content="",
                    status=MessageStatus.pending,
                    reply_to_message_id=user_message.id,
                    created_at=now_naive,
                    updated_at=now_naive,
                )
                db.add(assistant_message)
                await db.flush()
                return user_message.id, assistant_message.id

            def make_run(user_message_id: UUID, assistant_message_id: UUID) -> GenerationRun:
                return GenerationRun(
                    conversation_id=conversation_id,
                    user_message_id=user_message_id,
                    assistant_message_id=assistant_message_id,
                    provider="test",
                    model_name="test-model",
                    base_url_snapshot="https://example.com/v1",
                    api_protocol="chat_completions",
                    config_version=1,
                    config_snapshot={},
                    llm_profile_snapshot={},
                    status="running",
                    started_at=now_aware,
                    created_at=now_naive,
                    updated_at=now_naive,
                )

            user1_id, assistant1_id = await add_messages()
            run1 = make_run(user1_id, assistant1_id)
            db.add(run1)
            await db.commit()
            run1_id = run1.id

            # 同一会话第二个 running 任务必须被数据库部分唯一索引拒绝。
            user2_id, assistant2_id = await add_messages()
            db.add(make_run(user2_id, assistant2_id))
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()

            # 第一个任务结束后，新的 running 任务应该可以创建。
            run1 = await db.get(GenerationRun, run1_id)
            assert run1 is not None
            run1.status = "succeeded"
            await db.commit()

            user3_id, assistant3_id = await add_messages()
            db.add(make_run(user3_id, assistant3_id))
            await db.commit()
    finally:
        await engine.dispose()


def test_only_one_running_generation_per_conversation() -> None:
    asyncio.run(_verify_running_generation_index())
