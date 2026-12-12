"""业务异常。

Service 层不直接依赖 FastAPI，所以这里使用普通 Python 异常。
API 路由层再把这些异常转换成 HTTP 状态码。
"""


class UserNotFoundError(Exception):
    def __init__(self, user_id: str) -> None:
        super().__init__(f"User {user_id} was not found")
        self.user_id = user_id


class UserAlreadyExistsError(Exception):
    def __init__(self, email: str) -> None:
        super().__init__(f"User {email} already exists")
        self.email = email


class InvalidCredentialsError(Exception):
    """登录凭据无效。

    不区分“用户不存在”和“密码错误”，避免泄露账号是否存在。
    """

    def __init__(self) -> None:
        super().__init__("Invalid credentials")
