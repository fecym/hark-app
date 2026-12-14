from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def register_and_login(client: TestClient, email: str, password: str) -> dict:
    register = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "链路测试用户",
            "password": password,
        },
    )
    assert register.status_code == 201
    register_body = register.json()
    assert register_body["code"] == 0
    user = register_body["data"]

    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    assert login.status_code == 200
    login_body = login.json()
    assert login_body["code"] == 0
    session = login_body["data"]
    assert session["accessToken"]
    return {"user": user, "session": session}


def test_user_requires_bearer_token() -> None:
    email = f"user-{uuid4()}@example.com"
    password = "password123"

    with TestClient(app) as client:
        created = register_and_login(client, email, password)
        user = created["user"]
        session = created["session"]
        user_id = user["id"]

        unauthorized = client.get(f"/api/users/{user_id}")
        assert unauthorized.status_code == 401
        assert unauthorized.json() == {
            "code": 40101,
            "data": None,
            "message": "请先登录",
        }

        authorized = client.get(
            f"/api/users/{user_id}",
            headers={"Authorization": f"Bearer {session['accessToken']}"},
        )
        assert authorized.status_code == 200
        assert authorized.json()["code"] == 0
        assert authorized.json()["data"]["id"] == user_id
        assert authorized.json()["data"]["email"] == email

        other_email = f"other-{uuid4()}@example.com"
        other = register_and_login(client, other_email, password)
        forbidden = client.get(
            f"/api/users/{other['user']['id']}",
            headers={"Authorization": f"Bearer {session['accessToken']}"},
        )
        assert forbidden.status_code == 403
        assert forbidden.json() == {
            "code": 40301,
            "data": None,
            "message": "无权访问其他用户信息",
        }

        duplicate = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "displayName": "重复用户",
                "password": password,
            },
        )
        assert duplicate.status_code == 409
        assert duplicate.json() == {
            "code": 40901,
            "data": None,
            "message": "这个邮箱已经被使用了",
        }


def test_invalid_login_returns_401_not_404(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    email = f"login-{uuid4()}@example.com"
    password = "password123"

    with TestClient(app) as client:
        register = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "displayName": "登录测试",
                "password": password,
            },
        )
        assert register.status_code == 201

        wrong_password = client.post(
            "/api/auth/login",
            json={"username": email, "password": "wrong-password"},
        )
        missing_user = client.post(
            "/api/auth/login",
            json={"username": f"missing-{uuid4()}@example.com", "password": password},
        )

    for response in (wrong_password, missing_user):
        assert response.status_code == 401
        assert response.json() == {
            "code": 40101,
            "data": None,
            "message": "用户名或密码不正确",
        }
