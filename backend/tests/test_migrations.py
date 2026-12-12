import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

TEST_DB_PATH = Path(__file__).resolve().parents[1] / "test_hark.db"


def test_migrations_create_expected_tables() -> None:
    with TestClient(app):
        pass

    with sqlite3.connect(TEST_DB_PATH) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert {"users", "user_tokens", "alembic_version"} <= tables
