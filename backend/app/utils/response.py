"""统一响应格式工具。

成功：

    {"code": 0, "data": ..., "message": ...}

失败：

    {"code": 非0, "data": ..., "message": ...}
"""

from typing import Any

from fastapi.encoders import jsonable_encoder
from starlette.responses import JSONResponse


def success_response(
    data: Any = None,
    message: str = "success",
    status_code: int = 200,
) -> JSONResponse:
    """返回成功响应。

    code 固定为 0。
    status_code 默认 200；创建资源时可以传 201。
    jsonable_encoder 负责把 Pydantic 模型、UUID、datetime 等转成 JSON。
    """
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(
            {
                "code": 0,
                "data": data,
                "message": message,
            }
        ),
    )


def error_response(
    *,
    code: int,
    message: str,
    status_code: int,
    data: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """返回统一错误响应。

    code 是业务错误码，status_code 是 HTTP 状态码。
    两者可以相同，也可以不同；当前项目为了简单，多数情况下保持一致。
    headers 用于保留 X-Request-ID、WWW-Authenticate 等响应头。
    """
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content=jsonable_encoder(
            {
                "code": code,
                "data": data,
                "message": message,
            }
        ),
    )
