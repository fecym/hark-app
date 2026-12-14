"""语气模板业务逻辑。"""

from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tone import ToneTemplate
from app.schemas.tone import ToneWriteInput


class ToneService:
    """内置语气只读，用户只能维护自己的自定义语气。"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_tones(self, user_id: UUID) -> list[ToneTemplate]:
        builtin_query = (
            select(ToneTemplate)
            .where(
                ToneTemplate.is_builtin.is_(True),
                ToneTemplate.is_active.is_(True),
            )
            .order_by(ToneTemplate.sort_order.asc())
        )
        custom_query = (
            select(ToneTemplate)
            .where(
                ToneTemplate.owner_user_id == user_id,
                ToneTemplate.is_builtin.is_(False),
                ToneTemplate.is_active.is_(True),
            )
            .order_by(ToneTemplate.created_at.desc())
        )

        builtin_result = await self.db.execute(builtin_query)
        custom_result = await self.db.execute(custom_query)
        return [
            *builtin_result.scalars().all(),
            *custom_result.scalars().all(),
        ]

    async def create_tone(
        self,
        payload: ToneWriteInput,
        user_id: UUID,
    ) -> ToneTemplate:
        name = payload.name.strip()
        await self._ensure_name_available(name, user_id)

        tone = ToneTemplate(
            owner_user_id=user_id,
            key=f"custom_{uuid4().hex}",
            name=name,
            description=payload.description.strip(),
            is_builtin=False,
            is_active=True,
            sort_order=100,
        )
        self.db.add(tone)
        await self.db.commit()
        await self.db.refresh(tone)
        return tone

    async def update_tone(
        self,
        tone_id: UUID,
        payload: ToneWriteInput,
        user_id: UUID,
    ) -> ToneTemplate:
        tone = await self._get_owned_custom_tone(tone_id, user_id)
        name = payload.name.strip()
        await self._ensure_name_available(name, user_id, exclude_id=tone.id)

        tone.name = name
        tone.description = payload.description.strip()
        await self.db.commit()
        await self.db.refresh(tone)
        return tone

    async def delete_tone(self, tone_id: UUID, user_id: UUID) -> None:
        tone = await self._get_owned_custom_tone(tone_id, user_id)
        await self.db.delete(tone)
        await self.db.commit()

    async def get_tone_by_key(self, tone_key: str, user_id: UUID) -> ToneTemplate:
        result = await self.db.execute(
            select(ToneTemplate).where(
                ToneTemplate.key == tone_key,
                or_(
                    ToneTemplate.is_builtin.is_(True),
                    ToneTemplate.owner_user_id == user_id,
                ),
            )
        )
        tone = result.scalar_one_or_none()
        if tone is None:
            raise HTTPException(
                status_code=status.HTTP_200_OK,
                detail="语气模板不存在",
            )
        return tone
    async def _ensure_name_available(
        self,
        name: str,
        user_id: UUID,
        *,
        exclude_id: UUID | None = None,
    ) -> None:
        query = select(ToneTemplate).where(
            ToneTemplate.name == name,
            or_(
                ToneTemplate.is_builtin.is_(True),
                ToneTemplate.owner_user_id == user_id,
            ),
        )
        if exclude_id is not None:
            query = query.where(ToneTemplate.id != exclude_id)

        result = await self.db.execute(query)
        if result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="已有同名语气模板",
            )

    async def _get_owned_custom_tone(
        self,
        tone_id: UUID,
        user_id: UUID,
    ) -> ToneTemplate:
        result = await self.db.execute(
            select(ToneTemplate).where(ToneTemplate.id == tone_id)
        )
        tone = result.scalar_one_or_none()
        if tone is None:
            raise HTTPException(
                status_code=status.HTTP_200_OK,
                detail="语气模板不存在",
            )
        if tone.is_builtin or tone.owner_user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权修改该语气模板",
            )
        return tone
