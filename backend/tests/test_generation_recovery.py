import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.error_codes import ErrorCode
from app.main import app
from app.models import AssistantPreset, Conversation, GenerationRun, Message, User
from app.models.message import MessageKind, MessageRole, MessageStatus
from app.services.generation_recovery import INTERRUPTED_MESSAGE
from tests.conftest import TEST_DATABASE_URL


async def _create_interrupted_generation() -> tuple[UUID, UUID]:
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    now_naive = datetime.now(UTC).replace(tzinfo=None)
    now_aware = datetime.now(UTC)

    try:
        async with session_factory() as db:
            preset = await db.scalar(select(AssistantPreset).limit(1))
            assert preset is not None

            user = User(
                email=f"recovery-{uuid4()}@example.com",
                display_name="恢复测试",
                password="not-used",
            )
            db.add(user)
            await db.flush()

            conversation = Conversation(
                user_id=user.id,
                assistant_preset_id=preset.id,
                title="崩溃恢复测试",
                status="active",
                title_source="default",
                created_at=now_naive,
                updated_at=now_naive,
            )
            db.add(conversation)
            await db.flush()

            user_message = Message(
                conversation_id=conversation.id,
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
                conversation_id=conversation.id,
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

            run = GenerationRun(
                conversation_id=conversation.id,
                user_message_id=user_message.id,
                assistant_message_id=assistant_message.id,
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
            db.add(run)
            await db.commit()
            return run.id, assistant_message.id
    finally:
        await engine.dispose()


async def _load_recovered_state(
    run_id: UUID,
    assistant_message_id: UUID,
) -> tuple[str, int | None, str | None, bool, str, dict | None]:
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as db:
            run = await db.get(GenerationRun, run_id)
            message = await db.get(Message, assistant_message_id)
            assert run is not None
            assert message is not None
            return (
                run.status,
                run.error_code,
                run.error_message,
                run.finished_at is not None,
                message.status,
                message.metadata_,
            )
    finally:
        await engine.dispose()


def test_startup_marks_interrupted_generation_failed() -> None:
    run_id, assistant_message_id = asyncio.run(_create_interrupted_generation())

    # 进入 TestClient 上下文会触发 FastAPI lifespan 启动逻辑。
    with TestClient(app):
        pass

    (
        run_status,
        error_code,
        error_message,
        has_finished_at,
        message_status,
        message_metadata,
    ) = asyncio.run(_load_recovered_state(run_id, assistant_message_id))

    assert run_status == "failed"
    assert error_code == int(ErrorCode.INTERNAL_ERROR)
    assert error_message == INTERRUPTED_MESSAGE
    assert has_finished_at is True
    assert message_status == "failed"
    assert message_metadata == {
        "errorCode": int(ErrorCode.INTERNAL_ERROR),
        "message": INTERRUPTED_MESSAGE,
    }
