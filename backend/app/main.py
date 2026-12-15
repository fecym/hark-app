import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.error_handlers import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import AsyncSessionLocal, engine
from app.services.generation_recovery import fail_stale_running_generations

# 在创建应用前配置应用日志，保证 app.* logger 有独立 stdout handler。
configure_logging()

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """应用生命周期：启动时清理崩溃遗留任务，关闭时释放数据库连接。

    数据库结构由 Alembic 管理；这里只做运行期恢复，不自动建表。
    """
    try:
        async with AsyncSessionLocal() as db:
            await fail_stale_running_generations(db)
    except Exception:
        # 启动恢复失败不能直接让应用无法提供其它接口；记录完整异常方便排查。
        logger.exception("failed to recover stale generation runs on startup")

    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

app.include_router(api_router, prefix=settings.api_prefix)

# 注册全局异常处理器和 request_id 中间件。
# 必须在应用启动前完成注册。
register_exception_handlers(app)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {
        "message": "小记 API",
        "docs": "/docs",
        "health": f"{settings.api_prefix}/health",
    }
