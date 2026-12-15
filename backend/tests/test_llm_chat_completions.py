"""Chat Completions 协议实现测试。"""

from types import SimpleNamespace

import pytest

from app.llm.chat_completions import (
    ChatCompletionsProtocol,
    extract_chat_completion_result,
)
from app.llm.types import LLMCompleted, LLMMessage, LLMTextDelta, LLMUsage
from app.models.llm_profiles import LLMProtocol
from tests.llm_fakes import FakeOpenAIClient, make_profile


@pytest.mark.asyncio
async def test_chat_completions_complete() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    protocol = ChatCompletionsProtocol(client_factory=lambda profile, key: fake)

    result = await protocol.complete(
        profile=make_profile(LLMProtocol.chat_completions.value),
        api_key="secret",
        messages=[
            LLMMessage(role="system", content="系统提示"),
            LLMMessage(role="user", content="今天有点累"),
        ],
    )

    assert result.content == "听起来有点累。"
    assert result.input_tokens == 12
    assert result.output_tokens == 6
    assert fake.chat.completions.calls[0]["max_tokens"] == 512
    assert fake.closed is True


@pytest.mark.asyncio
async def test_chat_completions_temperature_is_omitted_when_none() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    protocol = ChatCompletionsProtocol(client_factory=lambda profile, key: fake)
    profile = make_profile(
        LLMProtocol.chat_completions.value,
        temperature=None,
    )

    await protocol.complete(
        profile=profile,
        api_key="secret",
        messages=[LLMMessage(role="user", content="你好")],
    )

    assert "temperature" not in fake.chat.completions.calls[0]


@pytest.mark.asyncio
async def test_chat_completions_stream() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    protocol = ChatCompletionsProtocol(client_factory=lambda profile, key: fake)

    events = [
        event
        async for event in protocol.stream(
            profile=make_profile(LLMProtocol.chat_completions.value),
            api_key="secret",
            messages=[LLMMessage(role="user", content="你好")],
        )
    ]

    assert [event.text for event in events if isinstance(event, LLMTextDelta)] == [
        "你好",
        "！",
    ]
    usage = next(event for event in events if isinstance(event, LLMUsage))
    assert usage.input_tokens == 4
    assert usage.output_tokens == 2
    assert isinstance(events[-1], LLMCompleted)
    assert events[-1].finish_reason == "stop"
    assert fake.chat.completions.calls[0]["stream"] is True
    assert fake.closed is True


def test_extract_chat_completion_empty_content() -> None:
    result = extract_chat_completion_result(
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=None),
                    finish_reason="stop",
                )
            ],
            usage=None,
        )
    )
    assert result.content == ""
