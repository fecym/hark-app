from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.config import settings
from app.core.error_handlers import register_exception_handlers


def build_test_app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/http-error")
    def http_error():
        raise HTTPException(status_code=400, detail="请求不合法")

    @app.get("/validate")
    def validate(value: int):
        return {"value": value}

    @app.get("/integrity-error")
    def integrity_error():
        raise IntegrityError(
            "INSERT INTO users",
            {},
            Exception("UNIQUE constraint failed: users.email"),
        )

    @app.get("/database-error")
    def database_error():
        raise SQLAlchemyError("database unavailable")

    @app.get("/unhandled-error")
    def unhandled_error():
        raise RuntimeError("debug-only-secret")

    return app


def test_http_and_validation_errors_use_envelope() -> None:
    app = build_test_app()
    with TestClient(app) as client:
        http_response = client.get("/http-error")
        validation_response = client.get("/validate", params={"value": "not-an-int"})

    assert http_response.status_code == 400
    assert http_response.json() == {
        "code": 40000,
        "data": None,
        "message": "请求不合法",
    }
    assert http_response.headers["X-Request-ID"]

    assert validation_response.status_code == 422
    validation_body = validation_response.json()
    assert validation_body["code"] == 42200
    assert validation_body["message"] == "请求参数校验失败"
    assert validation_body["data"]["errors"]
    assert "input" not in validation_body["data"]["errors"][0]
    assert "ctx" not in validation_body["data"]["errors"][0]


def test_development_errors_include_details(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    app = build_test_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        unhandled = client.get("/unhandled-error")
        integrity = client.get("/integrity-error")
        database = client.get("/database-error")

    assert unhandled.status_code == 500
    assert "debug-only-secret" in unhandled.json()["message"]
    assert unhandled.json()["data"]["exception"] == "RuntimeError"

    assert integrity.status_code == 409
    assert "UNIQUE constraint failed" in integrity.json()["message"]
    assert integrity.json()["data"]["exception"] == "IntegrityError"

    assert database.status_code == 503
    assert "database unavailable" in database.json()["message"]
    assert database.json()["data"]["exception"] == "SQLAlchemyError"


def test_production_errors_hide_internal_details(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    app = build_test_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        unhandled = client.get("/unhandled-error")
        integrity = client.get("/integrity-error")
        database = client.get("/database-error")

    assert unhandled.status_code == 500
    assert unhandled.json() == {
        "code": 50000,
        "data": None,
        "message": "服务器内部错误，请稍后重试",
    }
    assert "debug-only-secret" not in unhandled.text

    assert integrity.status_code == 409
    assert integrity.json() == {
        "code": 40901,
        "data": None,
        "message": "数据冲突，请检查后重试",
    }

    assert database.status_code == 503
    assert database.json() == {
        "code": 50301,
        "data": None,
        "message": "数据库暂时不可用，请稍后重试",
    }


def test_route_not_found_and_method_not_allowed_use_envelope() -> None:
    app = build_test_app()

    @app.get("/only-get")
    def only_get():
        return {"ok": True}

    with TestClient(app) as client:
        not_found = client.get("/missing-route")
        method_not_allowed = client.post("/only-get")

    assert not_found.status_code == 404
    assert not_found.json()["code"] == 40400
    assert not_found.json()["data"] is None
    assert not_found.json()["message"] == "Not Found"

    assert method_not_allowed.status_code == 405
    assert method_not_allowed.json()["code"] == 40500
    assert method_not_allowed.json()["data"] is None
    assert method_not_allowed.json()["message"] == "Method Not Allowed"
