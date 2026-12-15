import asyncio
import time
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app
from app.models import Conversation, Message
from tests.conftest import TEST_DATABASE_URL


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"time-{uuid4()}@example.com"
    password = "password123"
    client.post(
        "/api/auth/register",
        json={"email": email, "displayName": "时间测试", "password": password},
    )
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def parse_api_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def assert_utc_aware(value: datetime | None) -> None:
    assert value is not None
    assert value.tzinfo is not None
    assert value.utcoffset() == timedelta(0)


async def _load_conversation_times(conversation_id: str) -> tuple[Conversation, Message]:
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as db:
            conversation = await db.scalar(
                select(Conversation).where(Conversation.id == UUID(conversation_id))
            )
            message = await db.scalar(
                select(Message)
                .where(Message.conversation_id == UUID(conversation_id))
                .order_by(Message.created_at.asc())
                .limit(1)
            )
            assert conversation is not None
            assert message is not None
            return conversation, message
    finally:
        await engine.dispose()


def test_base_and_domain_times_are_utc_aware() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        created = client.post(
            "/api/conversations",
            headers=headers,
            json={"assistantKey": "listen", "title": "时间字段测试"},
        )
        assert created.status_code == 200
        data = created.json()["data"]
        conversation_id = data["id"]

        assert parse_api_datetime(data["createdAt"]).tzinfo is not None
        assert parse_api_datetime(data["updatedAt"]).utcoffset() == timedelta(0)

        conversation, message = asyncio.run(
            _load_conversation_times(conversation_id)
        )
        assert_utc_aware(conversation.created_at)
        assert_utc_aware(conversation.updated_at)
        assert_utc_aware(conversation.last_message_at)
        assert_utc_aware(message.created_at)
        assert_utc_aware(message.updated_at)
        before_updated_at = conversation.updated_at

        # 修改标题后，updated_at 应由 Base 的 onupdate=utc_now 自动维护。
        time.sleep(0.01)
        updated = client.patch(
            f"/api/conversations/{conversation_id}",
            headers=headers,
            json={"title": "新的时间标题"},
        )
        assert updated.status_code == 200
        after_conversation, _ = asyncio.run(
            _load_conversation_times(conversation_id)
        )
        assert_utc_aware(after_conversation.updated_at)
        assert after_conversation.updated_at > before_updated_at

        # 删除接口使用 Core update()，onupdate 仍应自动写入 UTC updated_at。
        deleted = client.delete(
            f"/api/conversations/{conversation_id}",
            headers=headers,
        )
        assert deleted.status_code == 200
        deleted_conversation, _ = asyncio.run(
            _load_conversation_times(conversation_id)
        )
        assert deleted_conversation.status == "deleted"
        assert_utc_aware(deleted_conversation.deleted_at)
        assert_utc_aware(deleted_conversation.updated_at)
