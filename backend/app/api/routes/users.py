from uuid import UUID

from fastapi import APIRouter, Depends, Query
from starlette.responses import JSONResponse

from app.api.deps import UserServiceDep
from app.schemas.user import UpdateUserRequest, UserOut
from app.utils.auth import SelfUserDep, get_current_user
from app.utils.response import success_response

# 整个 users Router 都要求登录。
# 只需要鉴权、不需要 current_user 数据的接口，不必再声明 current_user 参数。
router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("")
async def list_users(
    service: UserServiceDep,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> JSONResponse:
    """已登录用户可以访问列表接口。

    管理员权限模型尚未实现；当前先保证列表接口至少需要登录。
    """
    users = await service.list_users(limit=limit, offset=offset)
    return success_response(
        data=[UserOut.model_validate(user) for user in users],
        message="success",
    )


@router.get("/{user_id}")
async def get_user(current_user: SelfUserDep, user_id: UUID) -> JSONResponse:
    """返回当前登录用户自己的信息。

    SelfUserDep 统一完成：
    1. Bearer Token 鉴权；
    2. 读取路径参数 user_id；
    3. 校验 user_id 是否等于当前用户；
    4. 返回 current_user。

    因此路由函数不重复写 403 判断，也不重复查询数据库。
    """
    return success_response(
        data=UserOut.model_validate(current_user),
        message="success",
    )


@router.put("/{user_id}")
async def update_user_by_id(
    payload: UpdateUserRequest,
    user_id: UUID,
    current_user: SelfUserDep,
    service: UserServiceDep,
) -> JSONResponse:
    """更新当前登录用户自己的信息。

    SelfUserDep 已完成身份校验，直接使用 current_user.id，
    不再重复检查路径 user_id。
    """
    res = await service.update_user_by_id(current_user.id, payload)
    return success_response(message="success", data=res)
