import json
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_llm_client
from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError
from app.llm import (
    LLMCompleted,
    LLMResult,
    LLMTextDelta,
    LLMUsage,
)
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_PATH = BACKEND_DIR / "test_hark.db"


class FakeLLMClient:
    """同时实现同步/流式协议的测试替身。

    两个列表分开记录，测试可以验证“同步接口没有误调 stream”
    或“SSE 接口没有误调 complete”。
    """

    def __init__(
        self,
        *,
        result: LLMResult | None = None,
        error: AppError | None = None,
        chunks: list[str] | None = None,
        stream_error: AppError | None = None,
    ):
        self.result = result or LLMResult(
            content="听起来挺累的，先歇一会儿也没关系。",
            input_tokens=20,
            output_tokens=10,
            finish_reason="stop",
        )
        self.error = error
        self.chunks = chunks or [self.result.content]
        self.stream_error = stream_error
        self.calls = []
        self.stream_calls = []

    async def complete(self, *, profile, api_key, messages):
        self.calls.append(
            {
                "profile": profile,
                "api_key": api_key,
                "messages": messages,
            }
        )
        if self.error is not None:
            raise self.error
        return self.result

    async def stream(self, *, profile, api_key, messages):
        self.stream_calls.append(
            {
                "profile": profile,
                "api_key": api_key,
                "messages": messages,
            }
        )
        for chunk in self.chunks:
            yield LLMTextDelta(chunk)
        if self.stream_error is not None:
            raise self.stream_error
        yield LLMUsage(
            input_tokens=self.result.input_tokens,
            output_tokens=self.result.output_tokens,
        )
        yield LLMCompleted(finish_reason=self.result.finish_reason)


def register_and_login(client: TestClient) -> dict[str, str]:
    email = f"chat-{uuid4()}@example.com"
    password = "password123"

    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "displayName": "聊天测试",
            "password": password,
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"username": email, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def create_default_llm_profile(
    client: TestClient,
    headers: dict[str, str],
    *,
    protocol: str = "chat_completions",
) -> str:
    created = client.post(
        "/api/llm-profiles",
        headers=headers,
        json={
            "name": "测试模型",
            "provider": "openai_compatible",
            "apiProtocol": protocol,
            "baseUrl": "https://provider.example/v1",
            "apiKey": "sk-test-secret-12345678",
            "model": "test-model",
            "timeoutSeconds": 60,
            "temperature": 0.7,
            "maxOutputTokens": 512,
            "isActive": True,
        },
    )
    assert created.status_code == 201
    profile = created.json()["data"]
    assert profile["apiProtocol"] == protocol

    defaulted = client.post(
        f"/api/llm-profiles/{profile['id']}/set-default",
        headers=headers,
    )
    assert defaulted.status_code == 200
    return profile["id"]


def create_conversation(client: TestClient, headers: dict[str, str]) -> str:
    created = client.post(
        "/api/conversations",
        headers=headers,
        json={"assistantKey": "listen", "title": None},
    )
    assert created.status_code == 200
    return created.json()["data"]["id"]


def parse_sse_events(body: str) -> list[tuple[str, dict]]:
    """把 FastAPI 返回的 SSE 文本解析成 (event, data) 列表。"""
    events: list[tuple[str, dict]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
        assert data_lines, f"SSE block missing data: {block!r}"
        events.append((event_name, json.loads("\n".join(data_lines))))
    return events


@pytest.fixture
def restore_llm_dependency():
    yield
    app.dependency_overrides.pop(get_llm_client, None)


def test_send_message_json_success_and_idempotency(restore_llm_dependency) -> None:
    fake_llm = FakeLLMClient()
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    with TestClient(app) as client:
        headers = register_and_login(client)
        create_default_llm_profile(client, headers)
        conversation_id = create_conversation(client, headers)

        payload = {
            "clientMessageId": str(uuid4()),
            "content": "今天被领导当众批评了",
        }
        response = client.post(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
            json=payload,
        )

        assert response.status_code == 200
        body = response.json()
        assert body["code"] == 0
        data = body["data"]
        assert data["userMessage"]["content"] == payload["content"]
        assert data["userMessage"]["status"] == "completed"
        assert data["assistantMessage"]["content"] == fake_llm.result.content
        assert data["assistantMessage"]["status"] == "completed"
        assert data["generationId"]

        duplicate = client.post(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
            json=payload,
        )
        assert duplicate.status_code == 200
        assert duplicate.json()["data"]["assistantMessage"]["id"] == data["assistantMessage"]["id"]
        assert len(fake_llm.calls) == 1
        # 同步接口只能调用 complete，不能误走流式实现。
        assert fake_llm.stream_calls == []

        conversation = client.get(
            f"/api/conversations/{conversation_id}",
            headers=headers,
        )
        assert conversation.status_code == 200
        conversation_data = conversation.json()["data"]
        assert conversation_data["title"] == "今天被领导当众批评了"
        assert conversation_data["titleSource"] == "auto"
        assert conversation_data["titleGeneratedAt"] is not None

    with sqlite3.connect(TEST_DB_PATH) as connection:
        status, input_tokens, output_tokens = connection.execute(
            "SELECT status, input_tokens, output_tokens "
            "FROM generation_runs WHERE id = ?",
            (data["generationId"].replace("-", ""),),
        ).fetchone()

    assert status == "succeeded"
    assert input_tokens == 20
    assert output_tokens == 10


def test_send_message_without_default_profile_is_40903(restore_llm_dependency) -> None:
    fake_llm = FakeLLMClient()
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)
        response = client.post(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": "你好",
            },
        )

    assert response.status_code == 409
    assert response.json()["code"] == ErrorCode.PRECONDITION_FAILED
    assert response.json()["message"] == "尚未配置默认模型，请先前往设置页配置"
    assert fake_llm.calls == []


def test_model_failure_keeps_user_message_and_marks_failed(restore_llm_dependency) -> None:
    fake_llm = FakeLLMClient(
        error=AppError(
            code=ErrorCode.EXTERNAL_SERVICE_ERROR,
            message="模型服务暂时不可用，请稍后重试",
            status_code=502,
        )
    )
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    with TestClient(app) as client:
        headers = register_and_login(client)
        create_default_llm_profile(client, headers)
        conversation_id = create_conversation(client, headers)
        payload = {
            "clientMessageId": str(uuid4()),
            "content": "今天有点累",
        }
        response = client.post(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
            json=payload,
        )

        assert response.status_code == 502
        body = response.json()
        assert body["code"] == ErrorCode.EXTERNAL_SERVICE_ERROR
        assert body["data"]["persisted"] is True
        assistant_message_id = body["data"]["assistantMessageId"]

        history = client.get(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
        )
        messages = history.json()["data"]["list"]
        user_message = next(item for item in messages if item["role"] == "user")
        assistant_message = next(
            item for item in messages if item["id"] == assistant_message_id
        )
        assert user_message["content"] == "今天有点累"
        assert assistant_message["status"] == "failed"


def test_stream_message_sse_success_and_idempotent_replay(
    restore_llm_dependency,
) -> None:
    fake_llm = FakeLLMClient(chunks=["听起来", "挺累的。"])
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    with TestClient(app) as client:
        headers = register_and_login(client)
        create_default_llm_profile(client, headers)
        conversation_id = create_conversation(client, headers)
        payload = {
            "clientMessageId": str(uuid4()),
            "content": "今天被领导批评了",
        }

        response = client.post(
            f"/api/conversations/{conversation_id}/messages/stream",
            headers=headers,
            json=payload,
        )

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        events = parse_sse_events(response.text)
        assert [name for name, _ in events] == [
            "meta",
            "delta",
            "delta",
            "usage",
            "done",
        ]

        meta = events[0][1]
        assert meta["userMessageId"]
        assert meta["assistantMessageId"]
        assert meta["generationId"]
        assert "".join(data["text"] for name, data in events if name == "delta") == (
            "听起来挺累的。"
        )
        assert events[-1][1] == {
            "messageId": meta["assistantMessageId"],
            "status": "completed",
            "userMessageId": meta["userMessageId"],
            "generationId": meta["generationId"],
        }

        # SSE 入口只调用 stream，不应调用同步 complete。
        assert len(fake_llm.stream_calls) == 1
        assert fake_llm.calls == []

        history = client.get(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
        ).json()["data"]["list"]
        assistant_message = next(
            item for item in history if item["id"] == meta["assistantMessageId"]
        )
        assert assistant_message["content"] == "听起来挺累的。"
        assert assistant_message["status"] == "completed"

        # 相同 clientMessageId 再次请求：走 SSE 重放，不重复调用模型。
        duplicate = client.post(
            f"/api/conversations/{conversation_id}/messages/stream",
            headers=headers,
            json=payload,
        )
        assert duplicate.status_code == 200
        duplicate_events = parse_sse_events(duplicate.text)
        assert [name for name, _ in duplicate_events] == ["meta", "delta", "done"]
        assert duplicate_events[1][1]["text"] == "听起来挺累的。"
        assert duplicate_events[-1][1]["messageId"] == meta["assistantMessageId"]
        assert len(fake_llm.stream_calls) == 1

    with sqlite3.connect(TEST_DB_PATH) as connection:
        status, input_tokens, output_tokens = connection.execute(
            "SELECT status, input_tokens, output_tokens "
            "FROM generation_runs WHERE id = ?",
            (meta["generationId"].replace("-", ""),),
        ).fetchone()

    assert status == "succeeded"
    assert input_tokens == 20
    assert output_tokens == 10


def test_stream_message_prepare_error_stays_json(
    restore_llm_dependency,
) -> None:
    fake_llm = FakeLLMClient()
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    with TestClient(app) as client:
        headers = register_and_login(client)
        conversation_id = create_conversation(client, headers)

        response = client.post(
            f"/api/conversations/{conversation_id}/messages/stream",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": "你好",
            },
        )

    # prepare() 在 StreamingResponse 之前执行，因此这里仍然是普通 JSON 错误。
    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["code"] == ErrorCode.PRECONDITION_FAILED
    assert fake_llm.stream_calls == []


def test_stream_message_error_event_keeps_partial_content(
    restore_llm_dependency,
) -> None:
    fake_llm = FakeLLMClient(
        chunks=["先说到这里"],
        stream_error=AppError(
            code=ErrorCode.EXTERNAL_SERVICE_ERROR,
            message="模型服务中断",
            status_code=502,
        ),
    )
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    with TestClient(app) as client:
        headers = register_and_login(client)
        create_default_llm_profile(client, headers)
        conversation_id = create_conversation(client, headers)

        response = client.post(
            f"/api/conversations/{conversation_id}/messages/stream",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": "继续说",
            },
        )

        # HTTP 头在流开始时已经发出，所以流内错误使用 HTTP 200 + error 事件。
        assert response.status_code == 200
        events = parse_sse_events(response.text)
        assert [name for name, _ in events] == ["meta", "delta", "error"]
        error_data = events[-1][1]
        assert error_data["code"] == ErrorCode.EXTERNAL_SERVICE_ERROR
        assert error_data["persisted"] is True
        assert error_data["assistantMessageId"] == events[0][1]["assistantMessageId"]

        history = client.get(
            f"/api/conversations/{conversation_id}/messages",
            headers=headers,
        ).json()["data"]["list"]
        assistant_message = next(
            item
            for item in history
            if item["id"] == events[0][1]["assistantMessageId"]
        )
        assert assistant_message["status"] == "failed"
        assert assistant_message["content"] == "先说到这里"
