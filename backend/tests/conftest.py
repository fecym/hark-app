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

    yield

    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
