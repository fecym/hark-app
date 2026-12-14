"""全局异常处理。

统一响应：

成功：
    {"code": 0, "data": ..., "message": "..."}

失败：
    {"code": 业务码, "data": ..., "message": "..."}

约定：
1. 空列表、可选查询无结果是成功响应，不是异常；
2. AppError 表达业务异常，使用稳定业务码；
3. 参数校验、数据库冲突、数据库不可用和未预期异常集中兜底；
4. 开发环境展示调试信息，生产环境隐藏内部细节。
"""

import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.error_codes import ErrorCode, http_status_to_code
from app.core.exceptions import AppError
from app.utils.response import error_response

logger = logging.getLogger("app.errors")


def get_request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    return str(request_id) if request_id else uuid4().hex


def debug_data(request: Request, exc: Exception) -> dict[str, str]:
    return {
        "request_id": get_request_id(request),
        "exception": type(exc).__name__,
        "detail": str(exc),
        "method": request.method,
        "path": request.url.path,
    }


def error_headers(
    request: Request,
    source_headers: dict[str, str] | None = None,
) -> dict[str, str]:
    headers = dict(source_headers or {})
    headers["X-Request-ID"] = get_request_id(request)
    return headers


def register_exception_handlers(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", request_id)
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(
        request: Request,
        exc: AppError,
    ) -> JSONResponse:
        """处理所有可预期的业务异常。"""
        data = exc.data
        message = exc.message

        if exc.status_code >= 500:
            logger.warning(
                "AppError request_id=%s method=%s path=%s code=%s message=%s",
                get_request_id(request),
                request.method,
                request.url.path,
                exc.code,
                exc.message,
            )
            if settings.is_development:
                data = {
                    **(data if isinstance(data, dict) else {}),
                    **debug_data(request, exc),
                }
            else:
                data = None
                message = "服务器内部错误，请稍后重试"

        return error_response(
            code=exc.code,
            message=message,
            status_code=exc.status_code,
            data=data,
            headers=error_headers(request, exc.headers),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        """兜底处理 FastAPI/Starlette 自身的 HTTPException。

        404 且 detail 为默认 Not Found 时表示路由不存在，使用 40400；
        业务资源不存在应优先使用 ResourceNotFoundError(40401)。
        """
        is_server_error = exc.status_code >= 500
        code = http_status_to_code(exc.status_code)
        detail = str(exc.detail)

        if is_server_error:
            logger.warning(
                "HTTP server error request_id=%s method=%s path=%s detail=%s",
                get_request_id(request),
                request.method,
                request.url.path,
                detail,
            )
            message = detail if settings.is_development else "服务器内部错误，请稍后重试"
            data = debug_data(request, exc) if settings.is_development else None
        else:
            message = detail
            data = None

        return error_response(
            code=code,
            message=message,
            status_code=exc.status_code,
            data=data,
            headers=error_headers(request, exc.headers),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """Pydantic/FastAPI 参数校验失败。"""
        errors = [
            {
                "loc": list(error.get("loc", [])),
                "msg": error.get("msg", "参数不合法"),
                "type": error.get("type", "validation_error"),
            }
            for error in exc.errors()
        ]
        logger.warning(
            "request validation failed request_id=%s method=%s path=%s errors=%s",
            get_request_id(request),
            request.method,
            request.url.path,
            errors,
        )
        return error_response(
            code=ErrorCode.VALIDATION_ERROR,
            message="请求参数校验失败",
            status_code=422,
            data={"errors": errors},
            headers=error_headers(request),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(
        request: Request,
        exc: IntegrityError,
    ) -> JSONResponse:
        """数据库唯一、外键、非空等约束冲突。"""
        logger.exception(
            "IntegrityError request_id=%s method=%s path=%s",
            get_request_id(request),
            request.method,
            request.url.path,
        )
        return error_response(
            code=ErrorCode.CONFLICT,
            message=(
                f"数据库约束冲突：{exc.orig}"
                if settings.is_development
                else "数据冲突，请检查后重试"
            ),
            status_code=409,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(
        request: Request,
        exc: SQLAlchemyError,
    ) -> JSONResponse:
        """数据库连接、语法、连接池等异常。"""
        logger.exception(
            "SQLAlchemyError request_id=%s method=%s path=%s",
            get_request_id(request),
            request.method,
            request.url.path,
        )
        return error_response(
            code=ErrorCode.DATABASE_UNAVAILABLE,
            message=(
                f"数据库操作失败：{exc}"
                if settings.is_development
                else "数据库暂时不可用，请稍后重试"
            ),
            status_code=503,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """所有未捕获异常的统一兜底。"""
        logger.exception(
            "Unhandled exception request_id=%s method=%s path=%s",
            get_request_id(request),
            request.method,
            request.url.path,
        )
        return error_response(
            code=ErrorCode.INTERNAL_ERROR,
            message=(
                f"{type(exc).__name__}: {exc}"
                if settings.is_development
                else "服务器内部错误，请稍后重试"
            ),
            status_code=500,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )
