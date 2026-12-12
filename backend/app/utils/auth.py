from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repository import get_user_by_token

# HTTPBearer 会在 OpenAPI 中生成 Bearer securityScheme，
# Swagger 才会显示 Authorize 按钮。
#
# auto_error=False 让我们自己返回统一的 401 JSON，
# 而不是使用 FastAPI 默认的 403/参数校验响应。
bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: DbSession,
) -> User:
    """从 Authorization: Bearer <token> 中解析当前用户。

    - 没有请求头：401；
    - scheme 不是 Bearer：401；
    - token 不存在或已过期：401；
    - token 有效：返回对应用户。
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证方式不正确",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 当前实现每次受保护请求查询一次数据库：
    # token 和 user 通过 JOIN 在一次 SQL 中完成。
    # HTTPBearer 负责解析请求头；数据库查询负责失效校验和用户状态校验。
    user = await get_user_by_token(db, credentials.credentials)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录已失效，请重新登录",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# 路由使用这个类型别名即可：
# async def endpoint(current_user: CurrentUserDep): ...
#
# FastAPI 对同一次请求中的相同依赖有缓存，
# 即使多个依赖层都声明 CurrentUserDep，默认也只执行一次 get_current_user。
CurrentUserDep = Annotated[User, Depends(get_current_user)]


async def get_current_self_user(
    user_id: UUID,
    current_user: CurrentUserDep,
) -> User:
    """校验路径中的 user_id 是否是当前登录用户。

    这个依赖用于“用户只能访问自己”的接口。
    路由函数不需要再重复写 if current_user.id != user_id。
    """
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问其他用户信息",
        )
    return current_user


# 使用方式：
# async def get_user(current_user: SelfUserDep): ...
# 路径参数 user_id 会由 get_current_self_user 自动读取。
SelfUserDep = Annotated[User, Depends(get_current_self_user)]
