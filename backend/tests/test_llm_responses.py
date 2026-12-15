"""Responses 协议实现测试。"""

from types import SimpleNamespace

import pytest

from app.core.exceptions import AppError
from app.llm.responses import ResponsesProtocol, extract_responses_result
from app.llm.types import LLMCompleted, LLMMessage, LLMTextDelta, LLMUsage
from app.models.llm_profiles import LLMProtocol
from tests.llm_fakes import FakeOpenAIClient, make_profile


@pytest.mark.asyncio
async def test_responses_complete_separates_system_instructions() -> None:
    fake = FakeOpenAIClient(LLMProtocol.responses.value)
    protocol = ResponsesProtocol(client_factory=lambda profile, key: fake)

    result = await protocol.complete(
        profile=make_profile(LLMProtocol.responses.value),
        api_key="secret",
        messages=[
            LLMMessage(role="system", content="系统提示"),
            LLMMessage(role="user", content="今天有点累"),
        ],
    )

    call = fake.responses.calls[0]
    assert call["instructions"] == "系统提示"
    assert call["input"] == [{"role": "user", "content": "今天有点累"}]
    assert call["max_output_tokens"] == 512
    assert result.content == "我也觉得这件事挺累人的。"
    assert result.input_tokens == 15
    assert result.output_tokens == 8


@pytest.mark.asyncio
async def test_responses_stream() -> None:
    fake = FakeOpenAIClient(LLMProtocol.responses.value)
    protocol = ResponsesProtocol(client_factory=lambda profile, key: fake)

    events = [
        event
        async for event in protocol.stream(
            profile=make_profile(LLMProtocol.responses.value),
            api_key="secret",
            messages=[
                LLMMessage(role="system", content="系统提示"),
                LLMMessage(role="user", content="你好"),
            ],
        )
    ]

    assert [event.text for event in events if isinstance(event, LLMTextDelta)] == [
        "你好",
        "！",
    ]
    usage = next(event for event in events if isinstance(event, LLMUsage))
    assert usage.input_tokens == 5
    assert usage.output_tokens == 3
    assert isinstance(events[-1], LLMCompleted)
    call = fake.responses.calls[0]
    assert call["stream"] is True
    assert call["instructions"] == "系统提示"
    assert call["input"] == [{"role": "user", "content": "你好"}]
    assert fake.closed is True


@pytest.mark.asyncio
async def test_responses_stream_without_completed_event_raises() -> None:
    fake = FakeOpenAIClient(
        LLMProtocol.responses.value,
        responses_stream_events=[
            SimpleNamespace(type="response.output_text.delta", delta="你好")
        ],
    )
    protocol = ResponsesProtocol(client_factory=lambda profile, key: fake)

    with pytest.raises(AppError, match="流式响应提前结束"):
        [
            event
            async for event in protocol.stream(
                profile=make_profile(LLMProtocol.responses.value),
                api_key="secret",
                messages=[LLMMessage(role="user", content="你好")],
            )
        ]


def test_extract_responses_output_fallback() -> None:
    response = SimpleNamespace(
        output_text="",
        output=[
            SimpleNamespace(
                content=[
                    SimpleNamespace(type="output_text", text="第一段"),
                    SimpleNamespace(type="output_text", text="第二段"),
                ]
            )
        ],
        usage=SimpleNamespace(input_tokens=3, output_tokens=2),
        status="completed",
    )

    result = extract_responses_result(response)
    assert result.content == "第一段第二段"
