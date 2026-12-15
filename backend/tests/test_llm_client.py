from types import SimpleNamespace

import pytest

from app.llm.chat_completions_adapter import (
    ChatCompletionsAdapter,
    extract_chat_completion_result,
)
from app.llm.client import LLMClient
from app.llm.contracts import (
    LLMCompleted,
    LLMMessage,
    LLMTextDelta,
    LLMUsage,
)
from app.llm.responses_adapter import (
    ResponsesAdapter,
    extract_responses_result,
)
from app.models.llm_profiles import LLMProtocol


class FakeAsyncStream:
    """模拟 OpenAI SDK 返回的异步流。"""

    def __init__(self, items):
        self._iterator = iter(items)

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self._iterator)
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class FakeChatCompletions:
    def __init__(self):
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):
            return FakeAsyncStream(
                [
                    SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content="你好"),
                                finish_reason=None,
                            )
                        ],
                        usage=None,
                    ),
                    SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content="！"),
                                finish_reason=None,
                            )
                        ],
                        usage=None,
                    ),
                    SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content=None),
                                finish_reason="stop",
                            )
                        ],
                        usage=SimpleNamespace(
                            prompt_tokens=4,
                            completion_tokens=2,
                        ),
                    ),
                ]
            )
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="听起来有点累。"),
                    finish_reason="stop",
                )
            ],
            usage=SimpleNamespace(prompt_tokens=12, completion_tokens=6),
        )


class FakeResponses:
    def __init__(self):
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("stream"):
            return FakeAsyncStream(
                [
                    SimpleNamespace(type="response.output_text.delta", delta="你好"),
                    SimpleNamespace(type="response.output_text.delta", delta="！"),
                    SimpleNamespace(
                        type="response.completed",
                        response=SimpleNamespace(
                            usage=SimpleNamespace(input_tokens=5, output_tokens=3),
                            status="completed",
                        ),
                    ),
                ]
            )
        return SimpleNamespace(
            output_text="我也觉得这件事挺累人的。",
            usage=SimpleNamespace(input_tokens=15, output_tokens=8),
            status="completed",
        )


class FakeOpenAIClient:
    def __init__(self, protocol: str):
        self.chat = SimpleNamespace(completions=FakeChatCompletions())
        self.responses = FakeResponses() if protocol == "responses" else None
        self.closed = False

    async def close(self):
        self.closed = True


def make_profile(protocol: str):
    return SimpleNamespace(
        provider="openai_compatible",
        api_protocol=protocol,
        base_url="https://provider.example/v1",
        model_name="test-model",
        timeout_seconds=60,
        temperature=0.7,
        max_output_tokens=512,
    )


@pytest.mark.asyncio
async def test_chat_completions_adapter() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    client = ChatCompletionsAdapter(client_factory=lambda profile, key: fake)

    result = await client.complete(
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
async def test_responses_adapter_separates_system_instructions() -> None:
    fake = FakeOpenAIClient(LLMProtocol.responses.value)
    client = ResponsesAdapter(client_factory=lambda profile, key: fake)

    result = await client.complete(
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


@pytest.mark.asyncio
async def test_llm_client_selects_adapter_from_api_protocol() -> None:
    fake = FakeOpenAIClient(LLMProtocol.responses.value)
    client = LLMClient(client_factory=lambda profile, key: fake)

    result = await client.complete(
        profile=make_profile(LLMProtocol.responses.value),
        api_key="secret",
        messages=[LLMMessage(role="user", content="你好")],
    )

    assert result.content == "我也觉得这件事挺累人的。"
    assert len(fake.responses.calls) == 1


@pytest.mark.asyncio
async def test_temperature_is_omitted_when_profile_value_is_none() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    client = ChatCompletionsAdapter(client_factory=lambda profile, key: fake)
    profile = make_profile(LLMProtocol.chat_completions.value)
    profile.temperature = None

    await client.complete(
        profile=profile,
        api_key="secret",
        messages=[LLMMessage(role="user", content="你好")],
    )

    assert "temperature" not in fake.chat.completions.calls[0]


@pytest.mark.asyncio
async def test_chat_completions_adapter_stream() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    adapter = ChatCompletionsAdapter(client_factory=lambda profile, key: fake)

    events = [
        event
        async for event in adapter.stream(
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


@pytest.mark.asyncio
async def test_responses_adapter_stream() -> None:
    fake = FakeOpenAIClient(LLMProtocol.responses.value)
    adapter = ResponsesAdapter(client_factory=lambda profile, key: fake)

    events = [
        event
        async for event in adapter.stream(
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
