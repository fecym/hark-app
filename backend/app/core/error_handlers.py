"""全局异常处理。

目标：
1. 所有错误都返回 {code, data, message}；
2. 开发环境给出足够调试信息；
3. 生产环境不泄露数据库、SQL、异常类型等内部细节；
4. 每个请求有 request_id，方便把响应和服务端日志对应起来。

注意：
- 异常处理是最后一道防线，业务代码仍然应该主动抛出有意义的异常；
- 4xx 是可预期的客户端/业务错误；
- 5xx 是服务端异常，生产环境只返回通用提示。
"""

import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import (
    InvalidCredentialsError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from app.utils.response import error_response

# 使用独立 logger，方便后续接入文件日志、Sentry 或 OpenTelemetry。
logger = logging.getLogger("app.errors")


def get_request_id(request: Request) -> str:
    """获取当前请求的 request_id。

    正常情况下，request_id 由下面的 request_id_middleware 写入 request.state。
    如果异常发生在中间件写入之前，这里会生成一个临时 ID，保证日志仍可追踪。
    """
    request_id = getattr(request.state, "request_id", None)
    if request_id:
        return str(request_id)
    return uuid4().hex


def debug_data(request: Request, exc: Exception) -> dict[str, str]:
    """构造开发环境专用的错误详情。

    只能在 settings.is_development 为 True 时使用。
    生产环境绝不能把这个字典返回给客户端。
    """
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
    """给错误响应增加 X-Request-ID。

    source_headers 用来保留 HTTPException 自带的响应头，
    例如 401 的 WWW-Authenticate，或 429 的 Retry-After。
    """
    headers = dict(source_headers or {})
    headers["X-Request-ID"] = get_request_id(request)
    return headers


def register_exception_handlers(app: FastAPI) -> None:
    """把所有异常处理器注册到 FastAPI 应用。"""

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        """为每个请求生成 request_id，并写入响应头。

        如果客户端或网关已经传了 X-Request-ID，就继续透传；
        否则生成一个新的 UUID。
        """
        request_id = request.headers.get("X-Request-ID") or uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", request_id)
        return response

    @app.exception_handler(UserAlreadyExistsError)
    async def user_already_exists_handler(
        request: Request,
        exc: UserAlreadyExistsError,
    ) -> JSONResponse:
        """业务异常：邮箱已存在。

        这是可预期的 4xx 错误。
        生产环境返回固定中文提示；开发环境附带异常详情。
        """
        return error_response(
            code=409,
            message="这个邮箱已经被使用了",
            status_code=409,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )

    @app.exception_handler(InvalidCredentialsError)
    async def invalid_credentials_handler(
        request: Request,
        exc: InvalidCredentialsError,
    ) -> JSONResponse:
        """登录账号或密码错误统一返回 401。"""
        return error_response(
            code=401,
            message="用户名或密码不正确",
            status_code=401,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )

    @app.exception_handler(UserNotFoundError)
    async def user_not_found_handler(
        request: Request,
        exc: UserNotFoundError,
    ) -> JSONResponse:
        """业务异常：用户不存在。"""
        return error_response(
            code=404,
            message="用户不存在",
            status_code=404,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        """处理 FastAPI 主动抛出的 HTTPException。

        4xx：
        - 通常是业务错误；
        - detail 是开发者主动写的安全提示，可以原样返回。

        5xx：
        - 可能包含内部信息；
        - 开发环境保留 detail，生产环境替换成通用提示。
        """
        is_server_error = exc.status_code >= 500

        if is_server_error:
            message = str(exc.detail) if settings.is_development else "服务器内部错误"
            data = debug_data(request, exc) if settings.is_development else None

            # 5xx 说明是服务端问题，必须记录日志。
            logger.warning(
                "HTTP server error request_id=%s method=%s path=%s detail=%s",
                get_request_id(request),
                request.method,
                request.url.path,
                exc.detail,
            )
        else:
            message = str(exc.detail)
            data = None

        return error_response(
            code=exc.status_code,
            message=message,
            status_code=exc.status_code,
            data=data,
            # 保留 exc.headers，例如 401/429 可能需要的响应头。
            headers=error_headers(request, exc.headers),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """处理 Pydantic/FastAPI 请求参数校验错误。

        只返回 loc、msg、type：
        - 前端知道哪个字段错了；
        - 不返回 input 和 ctx，避免把密码等原始输入写回响应。
        """
        errors = [
            {
                "loc": list(error.get("loc", [])),
                "msg": error.get("msg", "参数不合法"),
                "type": error.get("type", "validation_error"),
            }
            for error in exc.errors()
        ]
        return error_response(
            code=422,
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
        """处理数据库完整性约束错误。

        常见原因：
        - 唯一索引冲突；
        - 外键不存在；
        - NOT NULL 字段为空。

        对客户端来说通常属于数据冲突，因此返回 409。
        开发环境显示底层 SQL 错误；生产环境绝不泄露表名和约束名。
        """
        logger.exception(
            "IntegrityError request_id=%s method=%s path=%s",
            get_request_id(request),
            request.method,
            request.url.path,
        )
        return error_response(
            code=409,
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
        """处理除 IntegrityError 以外的数据库异常。

        例如：
        - 连接失败；
        - SQL 语法错误；
        - 连接池超时。

        使用 503 表达“数据库暂时不可用”，比笼统的 500 更准确。
        """
        logger.exception(
            "SQLAlchemyError request_id=%s method=%s path=%s",
            get_request_id(request),
            request.method,
            request.url.path,
        )
        return error_response(
            code=503,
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
        """兜底处理所有未捕获异常。

        logger.exception 会自动记录当前 traceback。
        完整 traceback 只进服务端日志，不返回给客户端。
        """
        logger.exception(
            "Unhandled exception request_id=%s method=%s path=%s",
            get_request_id(request),
            request.method,
            request.url.path,
        )
        return error_response(
            code=500,
            message=(
                f"{type(exc).__name__}: {exc}"
                if settings.is_development
                else "服务器内部错误，请稍后重试"
            ),
            status_code=500,
            data=debug_data(request, exc) if settings.is_development else None,
            headers=error_headers(request),
        )
