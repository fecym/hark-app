import asyncio
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app
from app.schemas.conversation import MessageCreate
from app.services.assistant_service import AssistantService
from app.services.conversation_service import ConversationService
from app.services.generation_lifecycle import (
    GenerationLifecycle,
    PreparedGeneration,
)
from app.services.llm_profiles_service import LLMProfilesService
from app.services.tone_service import ToneService
from tests.conftest import TEST_DATABASE_URL


def register_login_and_create_data(client: TestClient) -> tuple[dict[str, str], str, str]:
    email = f"prepare-{uuid4()}@example.com"
    password = "password123"
    client.post(
        "/api/auth/register",
        json={"email": email, "displayName": "准备阶段测试", "password": password},
    )
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    data = login.json()["data"]
    headers = {"Authorization": f"Bearer {data['accessToken']}"}
    user_id = data["user"]["id"]

    profile = client.post(
        "/api/llm-profiles",
        headers=headers,
        json={
            "name": "准备阶段模型",
            "provider": "openai_compatible",
            "apiProtocol": "chat_completions",
            "baseUrl": "https://provider.example/v1",
            "apiKey": "sk-test-secret-12345678",
            "model": "test-model",
            "timeoutSeconds": 60,
            "temperature": 0.7,
            "maxOutputTokens": 512,
            "isActive": True,
        },
    )
    assert profile.status_code == 201
    profile_id = profile.json()["data"]["id"]
    defaulted = client.post(
        f"/api/llm-profiles/{profile_id}/set-default",
        headers=headers,
    )
    assert defaulted.status_code == 200

    conversation = client.post(
        "/api/conversations",
        headers=headers,
        json={"assistantKey": "listen", "title": "准备阶段会话"},
    )
    assert conversation.status_code == 200
    return headers, user_id, conversation.json()["data"]["id"]


async def _prepare_and_check_transaction(user_id: str, conversation_id: str) -> None:
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as db:
            assistant_service = AssistantService(db)
            tone_service = ToneService(db)
            conversation_service = ConversationService(
                db,
                assistant_service,
                tone_service,
            )
            lifecycle = GenerationLifecycle(
                db=db,
                conversation_service=conversation_service,
                llm_profiles_service=LLMProfilesService(db),
            )

            prepared = await lifecycle.prepare_generation(
                conversation_id=UUID(conversation_id),
                payload=MessageCreate(
                    client_message_id=str(uuid4()),
                    content="你好",
                ),
                user_id=UUID(user_id),
            )

            assert isinstance(prepared, PreparedGeneration)
            assert prepared.messages
            assert prepared.reservation.generation_run.status == "running"
            # 关键断言：构建上下文的 SELECT 事务已经显式结束，
            # 接下来调用模型时不会继续占用只读事务。
            assert db.in_transaction() is False
    finally:
        await engine.dispose()


def test_prepare_generation_ends_read_transaction_before_model_call() -> None:
    with TestClient(app) as client:
        _, user_id, conversation_id = register_login_and_create_data(client)

    # 上面已经拿到测试数据；现在用独立 Session 验证 prepare_generation 的事务状态。
    asyncio.run(_prepare_and_check_transaction(user_id, conversation_id))
