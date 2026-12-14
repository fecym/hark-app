from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"business-error-{uuid4()}@example.com"
    password = "password123"

    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "业务异常测试",
            "password": password,
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def test_create_conversation_with_unknown_assistant_is_42201() -> None:
    with TestClient(app) as client:
        headers = register_and_login(client)
        response = client.post(
            "/api/conversations",
            headers=headers,
            json={"assistantKey": "does-not-exist"},
        )

    assert response.status_code == 422
    assert response.json() == {
        "code": 42201,
        "data": {
            "field": "assistantKey",
            "assistantKey": "does-not-exist",
        },
        "message": "助手不存在或已停用",
    }
