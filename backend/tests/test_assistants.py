import asyncio

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app
from app.models.assistant_presets import AssistantPreset
from app.scripts.seed_assistants import seed_assistants
from tests.conftest import TEST_DATABASE_URL

EXPECTED_KEYS = ["listen", "pick", "night", "translate", "spark"]


def test_list_assistants_from_database() -> None:
    with TestClient(app) as client:
        response = client.get("/api/assistants")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["message"] == "获取助手列表成功"
    assert [item["key"] for item in body["data"]] == EXPECTED_KEYS

    first = body["data"][0]
    assert first["id"]
    assert first["defaultAiName"] == "小记"
    assert first["defaultUserName"] == "你"
    assert first["defaultToneKey"] == "gentle"
    assert first["defaultToneText"]
    assert first["defaultMaxReplyLen"] == 80
    assert first["isActive"] is True
    assert first["sortOrder"] == 10
    assert "systemPrompt" not in first
    assert "system_prompt" not in first


def test_get_assistant_by_key() -> None:
    with TestClient(app) as client:
        found = client.get("/api/assistants/listen")
        missing = client.get("/api/assistants/not-found")

    assert found.status_code == 200
    assert found.json()["data"]["key"] == "listen"
    assert found.json()["data"]["name"] == "树洞"

    assert missing.status_code == 404
    assert missing.json() == {
        "code": 404,
        "data": None,
        "message": "助手不存在",
    }


def test_seed_assistants_is_idempotent() -> None:
    async def run_seed_and_count() -> int:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as db:
                await seed_assistants(db)
                await seed_assistants(db)
                result = await db.execute(
                    select(func.count()).select_from(AssistantPreset)
                )
                return result.scalar_one()
        finally:
            await engine.dispose()

    assert asyncio.run(run_seed_and_count()) == 5
