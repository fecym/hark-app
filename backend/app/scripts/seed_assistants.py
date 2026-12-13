"""幂等写入内置助手预设。"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.assistants import ASSISTANTS
from app.db.session import AsyncSessionLocal
from app.models.assistant_presets import AssistantPreset


async def seed_assistants(db: AsyncSession) -> None:
    """按 key 更新或插入助手预设，重复执行不会产生重复数据。"""
    for item in ASSISTANTS:
        result = await db.execute(
            select(AssistantPreset).where(AssistantPreset.key == item["key"])
        )
        preset = result.scalar_one_or_none()

        if preset is None:
            db.add(AssistantPreset(**item))
            continue

        for field, value in item.items():
            setattr(preset, field, value)

    await db.commit()


async def main() -> None:
    async with AsyncSessionLocal() as db:
        await seed_assistants(db)

    print(f"助手预设 seed 完成：{len(ASSISTANTS)} 条")


if __name__ == "__main__":
    asyncio.run(main())
