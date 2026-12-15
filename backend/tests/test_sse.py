"""后端 SSE 编码层测试。"""

from app.api.sse import encode_sse_event, sse_response
from app.services.stream_message_service import StreamEvent


def test_encode_sse_event_format() -> None:
    encoded = encode_sse_event(
        StreamEvent(event="delta", data={"text": "听起来"})
    )
    assert encoded == 'event: delta\ndata: {"text":"听起来"}\n\n'


def test_sse_response_headers() -> None:
    async def empty_events():
        if False:
            yield StreamEvent(event="done", data={})

    response = sse_response(empty_events())
    assert response.media_type == "text/event-stream"
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
