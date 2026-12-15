"""幂等写入内置语气模板。

内置语气的唯一来源是 app/data/tones.py。
运行前必须先对目标数据库执行 Alembic migration，确保 tone_templates 表存在。
"""

import asyncio

from sqlalchemy import inspect, select, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.data.tones import TONES
from app.db.session import AsyncSessionLocal
from app.models.tone import ToneTemplate


async def _ensure_tone_table_exists(db: AsyncSession) -> None:
    """在执行 seed 前检查表是否存在，给出比数据库原生报错更清晰的提示。

    这一步不是用 create_all 兜底建表：表结构仍然只能由 Alembic 管理。
    目的只是尽早告诉开发者“当前连接的数据库还没迁移”，避免看到一长串
    sqlite3.OperationalError / asyncpg.UndefinedTableError 后不知道从哪里下手。
    """
    connection = await db.connection()
    table_exists = await connection.run_sync(
        lambda sync_connection: inspect(sync_connection).has_table(
            ToneTemplate.__tablename__
        )
    )
    if not table_exists:
        raise RuntimeError(
            "tone_templates 表不存在，无法写入内置语气。\n"
            "请先对当前数据库执行迁移：\n"
            "  cd backend && uv run alembic upgrade head\n"
            "如果命令里设置了 DATABASE_URL，alembic 和 seed_tones 必须指向同一个数据库。"
        )


async def seed_tones(db: AsyncSession) -> None:
    """按 key 更新或插入内置语气，并隐藏已下线的旧内置语气。

    规则：
    - 已存在的 key：用 app/data/tones.py 的最新值覆盖；
    - 新 key：插入并标记为内置；
    - 不在最新 TONES 中、但曾是内置的旧 key：is_active=False。

    不物理删除旧内置记录，是为了避免影响已经引用过该模板的历史数据；
    list_tones() 会过滤 is_active=True，所以下线记录不会出现在前端。
    """
    await _ensure_tone_table_exists(db)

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

    # 同步内置语气集合：
    # 例如旧数据里有 dongbei（东北大哥），新 TONES 改成 dongbei_girl（东北姑娘）后，
    # 旧 key 不能继续出现在接口列表里，因此将其停用而不是删除。
    builtin_keys = {item["key"] for item in TONES}
    await db.execute(
        update(ToneTemplate)
        .where(
            ToneTemplate.is_builtin.is_(True),
            ToneTemplate.key.notin_(builtin_keys),
        )
        .values(is_active=False)
    )

    await db.commit()


async def main() -> None:
    # 打印当前连接目标时隐藏密码，方便区分 PostgreSQL 与本地 SQLite 文件。
    safe_database_url = make_url(settings.database_url).render_as_string(
        hide_password=True
    )
    print(f"目标数据库：{safe_database_url}")

    try:
        async with AsyncSessionLocal() as db:
            await seed_tones(db)
    except RuntimeError as exc:
        # 迁移未执行时给出可执行的下一步，而不是整页数据库 traceback。
        raise SystemExit(f"seed_tones 失败：{exc}") from exc

    print(f"语气模板 seed 完成：{len(TONES)} 条")


if __name__ == "__main__":
    asyncio.run(main())
