import asyncio
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app
from app.models.tone import ToneTemplate
from app.scripts.seed_tones import seed_tones
from tests.conftest import TEST_DATABASE_URL

BUILTIN_KEYS = ["gentle", "tw_girl", "savage", "scholar", "anime", "dongbei"]


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"tone-{uuid4()}@example.com"
    password = "password123"

    register = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "语气测试",
            "password": password,
        },
    )
    assert register.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["data"]["accessToken"]
    return {"Authorization": f"Bearer {token}"}


def test_tone_list_requires_login() -> None:
    with TestClient(app) as client:
        response = client.get("/api/tones")

    assert response.status_code == 401
    assert response.json()["message"] == "请先登录"


def test_builtin_and_custom_tone_crud() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)

        listed = client.get("/api/tones", headers=headers)
        assert listed.status_code == 200
        builtin_tones = listed.json()["data"]
        assert [tone["key"] for tone in builtin_tones] == BUILTIN_KEYS
        assert builtin_tones[0]["isBuiltin"] is True
        assert builtin_tones[0]["isActive"] is True
        assert builtin_tones[0]["sortOrder"] == 10
        assert "is_builtin" not in builtin_tones[0]

        created = client.post(
            "/api/tones",
            headers=headers,
            json={
                "name": "深夜电台",
                "description": "语气轻、语速慢，多用短句。",
            },
        )
        assert created.status_code == 201
        custom = created.json()["data"]
        custom_id = custom["id"]
        assert custom["isBuiltin"] is False
        assert custom["key"].startswith("custom_")

        duplicate = client.post(
            "/api/tones",
            headers=headers,
            json={
                "name": "深夜电台",
                "description": "重复名称",
            },
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["code"] == 40901
        assert duplicate.json()["message"] == "已有同名语气模板"

        updated = client.patch(
            f"/api/tones/{custom_id}",
            headers=headers,
            json={
                "name": "深夜陪伴",
                "description": "轻声慢语，适合睡前聊天。",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["data"]["name"] == "深夜陪伴"

        builtin_id = builtin_tones[0]["id"]
        forbidden = client.patch(
            f"/api/tones/{builtin_id}",
            headers=headers,
            json={
                "name": "不能修改",
                "description": "不能修改",
            },
        )
        assert forbidden.status_code == 403
        assert forbidden.json()["code"] == 40301

        listed_again = client.get("/api/tones", headers=headers)
        assert len(listed_again.json()["data"]) == 7

        other_headers = register_and_login(client)
        other_list = client.get("/api/tones", headers=other_headers)
        assert len(other_list.json()["data"]) == 6
        other_forbidden = client.patch(
            f"/api/tones/{custom_id}",
            headers=other_headers,
            json={
                "name": "越权修改",
                "description": "不应该成功",
            },
        )
        assert other_forbidden.status_code == 403
        assert other_forbidden.json()["code"] == 40301

        deleted = client.delete(f"/api/tones/{custom_id}", headers=headers)
        assert deleted.status_code == 200
        assert len(client.get("/api/tones", headers=headers).json()["data"]) == 6


def test_seed_tones_is_idempotent() -> None:
    async def run_seed_and_count() -> int:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as db:
                await seed_tones(db)
                await seed_tones(db)
                result = await db.execute(
                    select(func.count())
                    .select_from(ToneTemplate)
                    .where(ToneTemplate.is_builtin.is_(True))
                )
                return result.scalar_one()
        finally:
            await engine.dispose()

    assert asyncio.run(run_seed_and_count()) == 6
