import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from starlette.responses import JSONResponse

from app.api.deps import (
    ConversationServiceDep,
    SendMessageServiceDep,
    StreamMessageServiceDep,
)
from app.schemas.ai_config import AIConfigUpdate
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
    MessageCreate,
)
from app.services.stream_message_service import StreamEvent
from app.utils.auth import CurrentUserDep, get_current_user
from app.utils.response import success_response

router = APIRouter(dependencies=[Depends(get_current_user)])


# POST /api/conversations
# GET /api/conversations?page=1&pageSize=50
# GET /api/conversations/{conversationId}
# PATCH /api/conversations/{conversationId}
# DELETE /api/conversations/{conversationId}
# PATCH /api/conversations/{conversationId}/ai-config
# POST /api/conversations/{conversationId}/ai-config/reset
# GET /api/conversations/{conversationId}/messages?cursor=&limit=50
# POST /api/conversations/{conversationId}/messages
# POST /api/conversations/{conversationId}/messages/stream


@router.post("")
async def create_conversation(
        payload: ConversationCreate,
        service: ConversationServiceDep,
        current_user: CurrentUserDep,

) -> JSONResponse:
    data = await service.create_conversation(payload, current_user.id)
    return success_response(message="会话创建成功", data=data)


@router.get("")
async def page_conversations(
        service: ConversationServiceDep,
        current_user: CurrentUserDep,
        page: Annotated[int, Query(title="Page number")] = 1,
        page_size: Annotated[int, Query(title="Page size")] = 50,
) -> JSONResponse:
    offset = (page - 1) * page_size
    total = await service.get_count(current_user.id, limit=page_size, offset=offset)
    conversation_list = await service.get_list(current_user.id, limit=page_size, offset=offset)
    return success_response(message="会话分页查询成功", data={"total": total, "list": conversation_list})


@router.get("/{conversation_id}")
async def get_conversation(
        conversation_id: UUID,
        service: ConversationServiceDep,
        current_user: CurrentUserDep
) -> JSONResponse:
    data = await service.get_conversation_by_id(current_user.id, conversation_id)
    return success_response(message="会话查询成功", data=data)

@router.patch("/{conversation_id}")
async def update_conversation(
        conversation_id: UUID,
        payload: ConversationUpdate,
        service: ConversationServiceDep,
        current_user: CurrentUserDep
) -> JSONResponse:
    data = await service.update_conversation(conversation_id,current_user.id, payload)
    return success_response(message="会话更新成功", data=data)

@router.delete("/{conversation_id}")
async def delete_conversation(
        conversation_id: UUID,
        service: ConversationServiceDep,
        current_user: CurrentUserDep
) -> JSONResponse:
    data = await service.delete_conversation(current_user.id, conversation_id)
    return success_response(message="会话删除成功", data=data)


@router.get("/{conversation_id}/messages")
async def get_conversation_messages(
        conversation_id: UUID,
        service: ConversationServiceDep,
        cursor: Annotated[UUID | None, Query(description="上一页最后一条消息的 id")] = None,
        limit: Annotated[int, Query(title="分页限制", ge=1, le=100)] = 20,
) -> JSONResponse:
    data = await service.get_messages_by_conversation_id(conversation_id, cursor, limit)
    return success_response(message="会话消息查询成功", data=data)

@router.patch("/{conversation_id}/ai-config")
async def update_conversation_ai_config(
        payload: AIConfigUpdate,
        conversation_id: UUID,
        service: ConversationServiceDep,
) -> JSONResponse:
    data = await service.update_conversation_ai_config(payload, conversation_id)
    return success_response(message="会话 AI 配置更新成功", data=data)



def _encode_sse_event(event: StreamEvent) -> str:
    """把业务事件编码成 SSE 文本。

    SSE 格式固定为：
        event: 事件名
        data: JSON 数据
        空行
    业务 Service 只产出 StreamEvent，不关心这些协议字符。
    """
    payload = json.dumps(event.data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event.event}\ndata: {payload}\n\n"


async def _encode_event_stream(
    events: AsyncIterator[StreamEvent],
) -> AsyncIterator[str]:
    """逐条编码事件。

    客户端断开时，StreamingResponse 会取消这里；取消会继续传递到
    StreamMessageService.stream() 的 CancelledError 分支，从而保存部分文本。
    """
    async for event in events:
        yield _encode_sse_event(event)


def _sse_response(events: AsyncIterator[StreamEvent]) -> StreamingResponse:
    """创建 SSE 响应，并关闭代理层缓冲，避免 token 被攒到最后才显示。"""
    return StreamingResponse(
        _encode_event_stream(events),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # Nginx 等反向代理看到这个头后不会缓冲 SSE 响应。
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{conversation_id}/messages")
async def send_message(
    conversation_id: UUID,
    payload: MessageCreate,
    service: SendMessageServiceDep,
    current_user: CurrentUserDep,
) -> JSONResponse:
    """同步发送入口：等待模型完整回复后一次性返回统一 JSON。"""
    result = await service.send_message(
        conversation_id,
        payload,
        current_user.id,
    )
    return success_response(
        data=result.model_dump(by_alias=True, mode="json"),
        message="消息发送成功",
    )


@router.post("/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: UUID,
    payload: MessageCreate,
    service: StreamMessageServiceDep,
    current_user: CurrentUserDep,
) -> StreamingResponse:
    """SSE 发送入口。

    关键顺序：先在普通 HTTP 请求阶段执行 prepare()，完成参数校验、归属校验、
    幂等检查和 T1 落库；全部通过后才返回 StreamingResponse。
    这样“未配置模型 / 正在生成 / 会话不存在”等错误仍然是普通 4xx JSON，
    只有模型调用阶段发生的错误才会变成 SSE 的 error 事件。
    """
    preparation = await service.prepare(
        conversation_id,
        payload,
        current_user.id,
    )
    return _sse_response(service.stream_prepared(preparation))
