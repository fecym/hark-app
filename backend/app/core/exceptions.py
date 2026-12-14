"""应用业务异常基础类。

设计约定：
1. 这里只保留按 HTTP 语义划分的少量基础异常类。
2. 具体业务原因通过 ErrorCode + message + data 组合表达，
   例如“助手不存在”“语气模板重名”“默认模型未配置”。
3. 不要为每个接口或每个业务名词都新建一个异常子类。
4. 只有出现特殊处理需求时才新增子类，例如：
   - 多个模块需要单独捕获并执行不同恢复逻辑；
   - 需要携带固定的复杂业务数据结构；
   - 需要特殊响应头或特殊日志策略。
5. 普通查询“没有数据”不是异常：
   - 列表为空返回 data=[]；
   - 可选查询为空返回 data=None；
   - 只有完成当前操作所必需的数据缺失时才抛 ResourceNotFoundError。
"""

from typing import Any

from app.core.error_codes import ErrorCode


class AppError(Exception):
    """所有可预期业务异常的基类。

    属性说明：
    - code：前端可稳定判断的业务错误码，例如 42201、40902；
    - status_code：HTTP 状态码，例如 400、401、403、404、409、422；
    - message：返回给调用方的业务说明；
    - data：可选的、安全的业务错误上下文，不包含密码、Token 等敏感数据；
    - headers：需要附加到 HTTP 响应的头，例如 WWW-Authenticate。
    """

    def __init__(
        self,
        *,
        code: int | ErrorCode,
        message: str,
        status_code: int,
        data: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = int(code)
        self.message = message
        self.status_code = status_code
        self.data = data
        self.headers = headers


class UnauthorizedError(AppError):
    """认证失败：没有登录、Token 失效或登录凭据错误。

    例子：
    - 401/40101：未登录或用户名密码错误；
    - 401/40102：Token 无效或过期；
    - 401/40103：Authorization Bearer 格式错误。
    """

    def __init__(
        self,
        message: str = "请先登录",
        *,
        code: int | ErrorCode = ErrorCode.UNAUTHORIZED,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppError):
    """已登录，但没有权限访问或修改目标资源。"""

    def __init__(
        self,
        message: str = "无权执行该操作",
        *,
        code: int | ErrorCode = ErrorCode.FORBIDDEN,
    ) -> None:
        super().__init__(code=code, message=message, status_code=403)


class ResourceNotFoundError(AppError):
    """完成当前操作所必需的路径资源或目标资源不存在。

    不要用它表示“列表查询没有结果”或“可选查询没有数据”。
    """

    def __init__(
        self,
        message: str = "资源不存在",
        *,
        code: int | ErrorCode = ErrorCode.RESOURCE_NOT_FOUND,
        data: Any = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=404,
            data=data,
        )


class ConflictError(AppError):
    """资源冲突或业务前置条件冲突。

    例子：
    - 409/40901：名称或唯一约束重复；
    - 409/40902：乐观锁版本冲突；
    - 409/40903：前置业务配置缺失，例如没有默认 LLM Profile。
    """

    def __init__(
        self,
        message: str,
        *,
        code: int | ErrorCode = ErrorCode.CONFLICT,
        data: Any = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=409,
            data=data,
        )


class BusinessRuleError(AppError):
    """请求语义或业务规则不满足。

    默认使用 HTTP 422，用于：
    - 请求体引用了不存在或不可用的资源；
    - 分页 cursor 无效；
    - 其他无法继续执行但需要客户端调整输入的业务规则。

    部分语义更接近 400 的错误可以显式传入 status_code=400，
    并通过不同的业务 code 区分。
    """

    def __init__(
        self,
        message: str,
        *,
        code: int | ErrorCode = ErrorCode.VALIDATION_ERROR,
        status_code: int = 422,
        data: Any = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status_code,
            data=data,
        )
