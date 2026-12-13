"""幂等写入内置语气模板。"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.tones import TONES
from app.db.session import AsyncSessionLocal
from app.models.tone import ToneTemplate


async def seed_tones(db: AsyncSession) -> None:
    """按 key 更新或插入内置语气，重复执行不会产生重复数据。"""
    for item in TONES:
        result = await db.execute(
            select(ToneTemplate).where(ToneTemplate.key == item["key"])
        )
        tone = result.scalar_one_or_none()

        if tone is None:
            db.add(
                ToneTemplate(
                    **item,
                    owner_user_id=None,
                    is_builtin=True,
                )
            )
            continue

        for field, value in item.items():
            setattr(tone, field, value)
        tone.owner_user_id = None
        tone.is_builtin = True

    await db.commit()


async def main() -> None:
    async with AsyncSessionLocal() as db:
        await seed_tones(db)

    print(f"语气模板 seed 完成：{len(TONES)} 条")


if __name__ == "__main__":
    asyncio.run(main())
