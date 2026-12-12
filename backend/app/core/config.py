from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置，优先从环境变量和 .env 读取。"""

    app_name: str = "小记 API"

    # 错误信息展示策略由 APP_ENV 决定，不要只看 DEBUG。
    # development/test -> 展示调试细节；production/prod -> 隐藏内部信息。
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api"
    database_url: str = "sqlite+aiosqlite:///./hark.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    secret_key: str = "dev-secret-change-me"
    access_token_expire_days: int = 1

    @property
    def is_development(self) -> bool:
        """当前是否为开发/测试环境。"""
        return self.app_env.lower() not in {"production", "prod"}

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """缓存配置对象，避免每次导入时重复读取环境变量。"""
    return Settings()


settings = get_settings()
