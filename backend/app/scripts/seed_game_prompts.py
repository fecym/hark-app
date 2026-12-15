"""幂等写入第一版小游戏题库。"""

import asyncio

from sqlalchemy import inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.data.game_prompts import GAME_PROMPTS
from app.db.session import AsyncSessionLocal
from app.models.game import GamePrompt


async def _ensure_game_prompt_table_exists(db: AsyncSession) -> None:
    """表不存在时给出可执行的迁移提示，而不是直接抛 SQL 异常。"""
    connection = await db.connection()
    exists = await connection.run_sync(
        lambda sync_connection: inspect(sync_connection).has_table(GamePrompt.__tablename__)
    )
    if not exists:
        raise RuntimeError(
            "game_prompts 表不存在，请先执行数据库迁移：\n"
            "  cd backend && uv run alembic upgrade head"
        )


async def seed_game_prompts(db: AsyncSession) -> None:
    """按 key 更新或插入题库，重复执行不会产生重复题目。"""
    await _ensure_game_prompt_table_exists(db)

    for item in GAME_PROMPTS:
        result = await db.execute(select(GamePrompt).where(GamePrompt.key == item["key"]))
        prompt = result.scalar_one_or_none()
        if prompt is None:
            db.add(GamePrompt(**item))
            continue

        for field, value in item.items():
            setattr(prompt, field, value)

    await db.commit()


async def main() -> None:
    # 打印当前连接目标（隐藏密码），避免切库后 seed 到了错误的数据库。
    safe_database_url = make_url(settings.database_url).render_as_string(hide_password=True)
    print(f"目标数据库：{safe_database_url}")

    try:
        async with AsyncSessionLocal() as db:
            await seed_game_prompts(db)
    except RuntimeError as exc:
        raise SystemExit(f"seed_game_prompts 失败：{exc}") from exc

    print(f"小游戏题库 seed 完成：{len(GAME_PROMPTS)} 条")


if __name__ == "__main__":
    asyncio.run(main())
