from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
    MessageCreate,
)

router = APIRouter()
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("")
async def list_conversations(db: DbSession) -> list[dict[str, object]]:
    """TODO：按当前用户查询会话列表。"""
    _ = db
    return []


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    db: DbSession,
) -> dict[str, str]:
    """TODO：创建会话并写入默认问候消息。"""
    _ = (payload, db)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="练习任务：完成 Conversation 模型、repository 和 service。",
    )


@router.get("/{conversation_id}")
async def get_conversation(
    conversation_id: UUID,
    db: DbSession,
) -> dict[str, str]:
    """TODO：查询单个会话，并校验它属于当前用户。"""
    _ = (conversation_id, db)
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED)


@router.patch("/{conversation_id}")
async def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    db: DbSession,
) -> dict[str, str]:
    """TODO：更新会话配置。"""
    _ = (conversation_id, payload, db)
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    db: DbSession,
) -> None:
    """TODO：软删除会话。"""
    _ = (conversation_id, db)
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED)


@router.post("/{conversation_id}/messages")
async def send_message(
    conversation_id: UUID,
    payload: MessageCreate,
    db: DbSession,
) -> dict[str, str]:
    """TODO：持久化消息，并用 SSE 流式返回模型回复。"""
    _ = (conversation_id, payload, db)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="练习任务：先完成普通 JSON 回复，再学习 StreamingResponse 和 SSE。",
    )
