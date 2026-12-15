import asyncio
from types import SimpleNamespace

import pytest

from app.llm.contracts import LLMMessage, LLMTextDelta
from app.services.generation_lifecycle import (
    GenerationReservation,
    PreparedGeneration,
)
from app.services.stream_message_service import (
    StreamMessageService,
    StreamPreparation,
)


class FakeLifecycle:
    """只记录 StreamMessageService 需要调用的生命周期方法。"""

    def __init__(self) -> None:
        self.cancelled_content: str | None = None

    async def update_generation_progress(self, reservation, content: str) -> None:
        raise AssertionError("本测试的流在 0.5 秒内结束，不应触发阶段刷新")

    async def mark_generation_cancelled(
        self,
        reservation,
        *,
        partial_content: str,
    ) -> None:
        self.cancelled_content = partial_content

    async def mark_generation_failed(self, *args, **kwargs) -> None:
        raise AssertionError("取消不应被当作模型失败")


class CancellingStreamer:
    async def stream(self, *, profile, api_key, messages):
        yield LLMTextDelta("已经生成")
        raise asyncio.CancelledError()


def make_preparation() -> StreamPreparation:
    # 这里只测试取消分支，不需要真实数据库对象。
    reservation = GenerationReservation(
        conversation=SimpleNamespace(id="conversation-id"),
        ai_config=SimpleNamespace(),
        profile=SimpleNamespace(),
        user_message=SimpleNamespace(id="user-message-id"),
        assistant_message=SimpleNamespace(id="assistant-message-id"),
        generation_run=SimpleNamespace(id="generation-id"),
    )
    return StreamPreparation(
        prepared=PreparedGeneration(reservation=reservation, api_key="secret"),
        messages=[LLMMessage(role="user", content="你好")],
    )


@pytest.mark.asyncio
async def test_stream_cancellation_saves_partial_content() -> None:
    lifecycle = FakeLifecycle()
    service = StreamMessageService(lifecycle, CancellingStreamer())

    generator = service.stream(make_preparation())

    assert (await anext(generator)).event == "meta"
    assert (await anext(generator)).event == "delta"
    with pytest.raises(asyncio.CancelledError):
        await anext(generator)

    assert lifecycle.cancelled_content == "已经生成"
