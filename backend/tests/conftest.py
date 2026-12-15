import asyncio
import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_PATH = BACKEND_DIR / "test_hark.db"
TEST_DATABASE_URL = f"sqlite+aiosqlite:///{TEST_DB_PATH}"

# 必须在 app.core.config 被导入之前设置。
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DEBUG"] = "false"
os.environ["APP_ENV"] = "test"
# 测试专用 Fernet key，避免测试依赖开发者本地 .env。
os.environ["LLM_API_KEY_ENCRYPTION_KEY"] = (
    "rO9ADvljhysrAbj1bPQJxeIOmtdl9lRAwKqkKDOC598="
)


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> Generator[None, None, None]:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")
    seed_test_data()

    yield

    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def seed_test_data() -> None:
    """在测试库执行迁移后写入内置助手和语气模板。"""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.scripts.seed_assistants import seed_assistants
    from app.scripts.seed_game_prompts import seed_game_prompts
    from app.scripts.seed_tones import seed_tones

    async def run_seed() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as db:
                await seed_assistants(db)
                await seed_tones(db)
                await seed_game_prompts(db)
        finally:
            await engine.dispose()

    asyncio.run(run_seed())
