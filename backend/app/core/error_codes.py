"""项目统一业务错误码。

HTTP 状态码表达传输语义；
code 表达前端可判断的稳定业务结果。
"""

from enum import IntEnum


class ErrorCode(IntEnum):
    SUCCESS = 0

    # 400：请求语义错误
    BAD_REQUEST = 40000
    INVALID_OLD_PASSWORD = 40001
    PASSWORD_UNCHANGED = 40002

    # 401：未登录或认证失效
    UNAUTHORIZED = 40101
    TOKEN_INVALID = 40102
    INVALID_AUTH_SCHEME = 40103

    # 403：无权限
    FORBIDDEN = 40301

    # 404：路由或路径资源不存在
    ROUTE_NOT_FOUND = 40400
    RESOURCE_NOT_FOUND = 40401

    # 405：请求方法错误
    METHOD_NOT_ALLOWED = 40500

    # 409：业务冲突或前置条件不满足
    CONFLICT = 40901
    VERSION_CONFLICT = 40902
    PRECONDITION_FAILED = 40903
    MESSAGE_GENERATION_IN_PROGRESS = 40904

    # 422：请求参数无效
    VALIDATION_ERROR = 42200
    INVALID_REFERENCE = 42201
    INVALID_CURSOR = 42202

    # 429：频率限制
    RATE_LIMITED = 42901

    # 5xx：服务端或外部依赖异常
    INTERNAL_ERROR = 50000
    NOT_IMPLEMENTED = 50100
    EXTERNAL_SERVICE_ERROR = 50201
    DATABASE_UNAVAILABLE = 50301


def http_status_to_code(status_code: int) -> int:
    """为未转换为 AppError 的 HTTPException 提供稳定业务码。"""
    mapping = {
        400: ErrorCode.BAD_REQUEST,
        401: ErrorCode.UNAUTHORIZED,
        403: ErrorCode.FORBIDDEN,
        404: ErrorCode.ROUTE_NOT_FOUND,
        405: ErrorCode.METHOD_NOT_ALLOWED,
        409: ErrorCode.CONFLICT,
        422: ErrorCode.VALIDATION_ERROR,
        429: ErrorCode.RATE_LIMITED,
    }
    if status_code in mapping:
        return int(mapping[status_code])
    if status_code >= 500:
        return int(ErrorCode.INTERNAL_ERROR)
    return int(ErrorCode.BAD_REQUEST)
