import sqlite3
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.crypto import decrypt_api_key
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_PATH = BACKEND_DIR / "test_hark.db"


def register_and_login(client: TestClient) -> str:
    email = f"llm-{uuid4()}@example.com"
    password = "password123"

    register = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "模型配置测试",
            "password": password,
        },
    )
    assert register.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    return login.json()["data"]["accessToken"]


def test_api_key_is_encrypted_and_never_returned() -> None:
    with TestClient(app) as client:
        token = register_and_login(client)
        headers = {"Authorization": f"Bearer {token}"}

        created = client.post(
            "/api/llm-profiles",
            headers=headers,
            json={
                "name": "测试模型",
                "provider": "openai_compatible",
                "baseUrl": "https://provider.example/v1",
                "apiKey": "sk-test-secret-12345678",
                "model": "test-model",
                "timeoutSeconds": 60,
                "temperature": 0.7,
                "maxOutputTokens": 2048,
                "isActive": True,
            },
        )

        assert created.status_code == 201
        created_data = created.json()["data"]
        profile_id = created_data["id"]
        assert created_data["hasApiKey"] is True
        assert created_data["apiKeyLast4"] == "5678"
        assert created_data["model"] == "test-model"
        assert "apiKey" not in created_data
        assert "apiKeyCiphertext" not in created_data

        with sqlite3.connect(TEST_DB_PATH) as connection:
            ciphertext, last4 = connection.execute(
                "SELECT api_key_ciphertext, api_key_last4 "
                "FROM llm_profiles WHERE id = ?",
                (profile_id.replace("-", ""),),
            ).fetchone()

        assert ciphertext
        assert ciphertext != "sk-test-secret-12345678"
        assert decrypt_api_key(ciphertext) == "sk-test-secret-12345678"
        assert last4 == "5678"

        listed = client.get("/api/llm-profiles", headers=headers)
        assert listed.status_code == 200
        listed_data = listed.json()["data"]
        assert len(listed_data) == 1
        assert listed_data[0]["hasApiKey"] is True
        assert "apiKeyCiphertext" not in listed_data[0]

        updated = client.patch(
            f"/api/llm-profiles/{profile_id}",
            headers=headers,
            json={"name": "更新名称"},
        )
        assert updated.status_code == 200
        assert updated.json()["data"]["apiKeyLast4"] == "5678"

        rotated = client.patch(
            f"/api/llm-profiles/{profile_id}",
            headers=headers,
            json={"apiKey": "sk-rotated-secret-abcd"},
        )
        assert rotated.status_code == 200
        assert rotated.json()["data"]["hasApiKey"] is True
        assert rotated.json()["data"]["apiKeyLast4"] == "abcd"

        cleared = client.patch(
            f"/api/llm-profiles/{profile_id}",
            headers=headers,
            json={"apiKey": None},
        )
        assert cleared.status_code == 200
        assert cleared.json()["data"]["hasApiKey"] is False
        assert cleared.json()["data"]["apiKeyLast4"] is None
