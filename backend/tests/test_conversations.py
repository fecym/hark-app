from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"conversation-{uuid4()}@example.com"
    password = "password123"
    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "会话测试",
            "password": password,
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def create_conversation(client: TestClient, headers: dict[str, str], title: str) -> str:
    response = client.post(
        "/api/conversations",
        headers=headers,
        json={"assistantKey": "listen", "title": title},
    )
    assert response.status_code == 200
    assert response.json()["code"] == 0
    return response.json()["data"]["id"]


def test_conversation_list_pagination_and_summary_fields() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        created_ids = [
            create_conversation(client, headers, f"测试会话 {index}")
            for index in range(3)
        ]

        # 另一个用户的会话不应该出现在当前用户的 total/list 中。
        other_headers = register_and_login(client)
        create_conversation(client, other_headers, "另一个用户的会话")

        page1 = client.get(
            "/api/conversations?page=1&pageSize=2",
            headers=headers,
        )
        assert page1.status_code == 200
        body = page1.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["total"] == 3
        assert data["hasMore"] is True
        assert len(data["list"]) == 2

        first = data["list"][0]
        assert first["assistantKey"] == "listen"
        assert first["messagePreview"]
        assert "assistant_key" not in first
        assert "message_preview" not in first
        assert {
            "id",
            "title",
            "assistantKey",
            "status",
            "titleSource",
            "lastMessageAt",
            "messagePreview",
            "createdAt",
            "updatedAt",
        }.issubset(first.keys())

        page2 = client.get(
            "/api/conversations?page=2&pageSize=2",
            headers=headers,
        )
        assert page2.status_code == 200
        page2_data = page2.json()["data"]
        # 修复点：第 2 页的 total 不能被 COUNT 查询的 offset/limit 截掉。
        assert page2_data["total"] == 3
        assert page2_data["hasMore"] is False
        assert len(page2_data["list"]) == 1

        returned_ids = {
            item["id"] for item in data["list"] + page2_data["list"]
        }
        assert returned_ids == set(created_ids)
