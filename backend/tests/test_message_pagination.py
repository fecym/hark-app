"""消息历史游标分页测试。

重点验证：
1. 响应字段统一使用 nextCursor；
2. nextCursor 指向本页最后一条消息，而不是多查出来用于判断 hasMore 的那一条；
3. 连续翻页不会重复，也不会跳过消息；
4. 没有更早消息时 hasMore=False 且 nextCursor=null。
"""

import asyncio
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app
from app.models import Message
from app.models.message import MessageKind, MessageRole, MessageStatus
from app.utils.time import utc_now
from tests.conftest import TEST_DATABASE_URL


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"message-page-{uuid4()}@example.com"
    password = "password123"
    register = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "消息分页测试",
            "password": password,
        },
    )
    assert register.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def create_conversation(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/conversations",
        headers=headers,
        json={"assistantKey": "listen"},
    )
    assert response.status_code == 200
    return response.json()["data"]["id"]


async def insert_messages(conversation_id: str, count: int = 7) -> None:
    """写入一批比 greeting 更新的消息，方便验证从新到旧翻页。"""
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    base_time = utc_now() + timedelta(days=1)
    try:
        async with session_factory() as db:
            db.add_all(
                [
                    Message(
                        conversation_id=UUID(conversation_id),
                        role=MessageRole.user,
                        kind=MessageKind.chat,
                        content=f"分页消息-{index}",
                        status=MessageStatus.completed,
                        created_at=base_time + timedelta(seconds=index),
                    )
                    for index in range(count)
                ]
            )
            await db.commit()
    finally:
        await engine.dispose()


def test_message_history_uses_next_cursor_and_does_not_skip_items() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)

    asyncio.run(insert_messages(conversation_id))

    with TestClient(app) as client:
        page1 = client.get(
            f"/api/conversations/{conversation_id}/messages?limit=3",
            headers=headers,
        )
        assert page1.status_code == 200
        data1 = page1.json()["data"]
        assert "cursor" not in data1
        assert data1["hasMore"] is True
        assert [item["content"] for item in data1["list"]] == [
            "分页消息-6",
            "分页消息-5",
            "分页消息-4",
        ]
        # 关键：游标是本页最后一条（消息-4），不是多查出的消息-3。
        assert data1["nextCursor"] == data1["list"][-1]["id"]

        page2 = client.get(
            f"/api/conversations/{conversation_id}/messages",
            params={"cursor": data1["nextCursor"], "limit": 3},
            headers=headers,
        )
        assert page2.status_code == 200
        data2 = page2.json()["data"]
        assert data2["hasMore"] is True
        assert [item["content"] for item in data2["list"]] == [
            "分页消息-3",
            "分页消息-2",
            "分页消息-1",
        ]
        assert data2["nextCursor"] == data2["list"][-1]["id"]

        page3 = client.get(
            f"/api/conversations/{conversation_id}/messages",
            params={"cursor": data2["nextCursor"], "limit": 3},
            headers=headers,
        )
        assert page3.status_code == 200
        data3 = page3.json()["data"]
        assert data3["hasMore"] is False
        assert data3["nextCursor"] is None
        # 最后剩下分页消息-0 和会话创建时的 greeting 消息。
        assert [item["kind"] for item in data3["list"]] == ["chat", "greeting"]
        assert data3["list"][0]["content"] == "分页消息-0"
        assert not data3["list"][1]["content"].startswith("分页消息-")


def test_message_history_rejects_invalid_cursor() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)

        response = client.get(
            f"/api/conversations/{conversation_id}/messages",
            params={"cursor": str(uuid4())},
            headers=headers,
        )
        assert response.status_code == 422
        assert response.json()["code"] == 42202
