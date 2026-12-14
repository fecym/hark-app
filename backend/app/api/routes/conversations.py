from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from starlette.responses import JSONResponse

from app.api.deps import ConversationServiceDep
from app.schemas.ai_config import AIConfigUpdate
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
)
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

