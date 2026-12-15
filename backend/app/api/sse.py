"""HTTP SSE 响应编码层。

这一层只负责把业务层的 StreamEvent 变成浏览器能识别的 SSE 文本：

    event: delta
    data: {"text":"你好"}

它不知道 Chat Completions、Responses、模型调用或数据库事务。
这样模型协议和 HTTP 传输格式互不干扰。
"""

import json
from collections.abc import AsyncIterator

from fastapi.responses import StreamingResponse

from app.services.stream_message_service import StreamEvent


def encode_sse_event(event: StreamEvent) -> str:
    """把单条业务事件编码成 SSE 格式。

    SSE 协议要求事件之间用空行分隔：
        event: 事件名
        data: JSON 数据
        空行
    """
    payload = json.dumps(event.data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event.event}\ndata: {payload}\n\n"


async def encode_event_stream(
    events: AsyncIterator[StreamEvent],
) -> AsyncIterator[str]:
    """逐条编码事件，供 StreamingResponse 使用。

    客户端断开时，StreamingResponse 会取消这个生成器；取消会继续传到
    StreamMessageService.stream() 的 CancelledError 分支，保存已生成文本。
    """
    async for event in events:
        yield encode_sse_event(event)


def sse_response(events: AsyncIterator[StreamEvent]) -> StreamingResponse:
    """创建 SSE 响应并避免代理层缓冲。

    X-Accel-Buffering: no 用于告诉 Nginx 等反向代理不要攒够缓冲区才发送，
    这样浏览器才能及时看到 delta 事件。
    """
    return StreamingResponse(
        encode_event_stream(events),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
