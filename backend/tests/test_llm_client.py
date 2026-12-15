"""LLMClient 分派和统一检查测试。"""

import pytest

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError, ConflictError
from app.llm.client import LLMClient
from app.llm.types import LLMMessage
from app.models.llm_profiles import LLMProtocol
from tests.llm_fakes import FakeOpenAIClient, make_profile


@pytest.mark.asyncio
async def test_llm_client_dispatches_chat_completions() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    client = LLMClient(client_factory=lambda profile, key: fake)

    result = await client.complete(
        profile=make_profile(LLMProtocol.chat_completions.value),
        api_key="secret",
        messages=[LLMMessage(role="user", content="你好")],
    )

    assert result.content == "听起来有点累。"
    assert len(fake.chat.completions.calls) == 1


@pytest.mark.asyncio
async def test_llm_client_dispatches_responses() -> None:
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
async def test_llm_client_rejects_empty_content() -> None:
    fake = FakeOpenAIClient(
        LLMProtocol.chat_completions.value,
        chat_content="   ",
    )
    client = LLMClient(client_factory=lambda profile, key: fake)

    with pytest.raises(AppError, match="模型返回内容为空") as exc_info:
        await client.complete(
            profile=make_profile(LLMProtocol.chat_completions.value),
            api_key="secret",
            messages=[LLMMessage(role="user", content="你好")],
        )

    assert exc_info.value.code == ErrorCode.EXTERNAL_SERVICE_ERROR


@pytest.mark.asyncio
async def test_llm_client_rejects_unknown_protocol() -> None:
    fake = FakeOpenAIClient(LLMProtocol.chat_completions.value)
    client = LLMClient(client_factory=lambda profile, key: fake)

    with pytest.raises(ConflictError) as exc_info:
        await client.complete(
            profile=make_profile("unknown_protocol"),
            api_key="secret",
            messages=[LLMMessage(role="user", content="你好")],
        )

    assert exc_info.value.code == ErrorCode.PRECONDITION_FAILED
