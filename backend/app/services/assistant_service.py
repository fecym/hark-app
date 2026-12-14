"""内置助手预设的只读业务逻辑。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import ErrorCode
from app.core.exceptions import BusinessRuleError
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

    async def find_assistant_by_key(
        self,
        assistant_key: str,
    ) -> AssistantPreset | None:
        """查询启用助手；查不到时返回 None，供普通 GET 查询使用。"""
        query = select(AssistantPreset).where(
            AssistantPreset.key == assistant_key,
            AssistantPreset.is_active.is_(True),
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_assistant_by_key(self, assistant_key: str) -> AssistantPreset:
        """创建会话等操作需要助手时必须存在，否则返回业务异常 42201。"""
        assistant = await self.find_assistant_by_key(assistant_key)
        if assistant is None:
            raise BusinessRuleError(
                "助手不存在或已停用",
                code=ErrorCode.INVALID_REFERENCE,
                data={"field": "assistantKey", "assistantKey": assistant_key},
            )
        return assistant
