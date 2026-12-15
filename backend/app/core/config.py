from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py 位于 backend/app/core/config.py：
# parents[0] = core，parents[1] = app，parents[2] = backend。
# 固定 .env 路径，避免从仓库根目录或 IDE 启动时因 cwd 不同而读不到 backend/.env。
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """应用配置，优先从环境变量和 .env 读取。"""

    app_name: str = "小记 API"

    # 错误信息展示策略由 APP_ENV 决定，不要只看 DEBUG。
    # development/test -> 展示调试细节；production/prod -> 隐藏内部信息。
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api"
    database_url: str
    cors_origins: list[str] = ["http://localhost:5173"]
    secret_key: str = "dev-secret-change-me"
    # 第三方模型 API Key 的加密密钥，必须与 JWT SECRET_KEY 分开。
    llm_api_key_encryption_key: SecretStr = SecretStr("")
    access_token_expire_days: int = 1

    @property
    def is_development(self) -> bool:
        """当前是否为开发/测试环境。"""
        return self.app_env.lower() not in {"production", "prod"}

    # 读取优先级：
    # 1. 启动进程时传入的环境变量（例如 DATABASE_URL=...，优先级最高）；
    # 2. 这里的 backend/.env 文件；
    # 3. 字段默认值（database_url 当前故意不设默认值，避免静默回退到 SQLite）。
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """缓存配置对象，避免每次导入时重复读取环境变量。"""
    return Settings()


settings = get_settings()
