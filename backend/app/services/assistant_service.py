"""内置助手预设的只读业务逻辑。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assistant_presets import AssistantPreset


class AssistantService:
    """当前不支持助手 CRUD，只提供启用预设的读取能力。"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_assistants(self) -> list[AssistantPreset]:
        query = (
            select(AssistantPreset)
            .where(AssistantPreset.is_active.is_(True))
            .order_by(AssistantPreset.sort_order.asc())
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_assistant_by_key(self, assistant_key: str) -> AssistantPreset:
        query = select(AssistantPreset).where(
            AssistantPreset.key == assistant_key,
            AssistantPreset.is_active.is_(True),
        )
        result = await self.db.execute(query)
        assistant = result.scalar_one_or_none()
        if assistant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="助手不存在",
            )
        return assistant
