from fastapi import APIRouter, HTTPException, status
from starlette.responses import JSONResponse

from app.api.deps import UserServiceDep
from app.core.exceptions import UserAlreadyExistsError
from app.schemas.user import AuthLogin, AuthSessionOut, UpdatePasswordRequest, UserCreate, UserOut
from app.utils.auth import CurrentUserDep
from app.utils.response import success_response

router = APIRouter()


@router.post("/register")
async def register(payload: UserCreate, service: UserServiceDep) -> JSONResponse:
    try:
        user = await service.create_user(payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="这个邮箱已经被使用了",
        ) from exc

    return success_response(
        data=UserOut.model_validate(user),
        message="注册成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.post("/login")
async def login(payload: AuthLogin, service: UserServiceDep):
    user_token, user = await service.login(payload.username, payload.password)

    data = AuthSessionOut(
        access_token=user_token.token,
        expires_at=user_token.expires_at,
        user=UserOut.model_validate(user),
    )
    return success_response(
        data=data,
        message="登录成功",
    )


@router.get("/me")
async def get_me(user: CurrentUserDep):
    return success_response(data=UserOut.model_validate(user), message="获取当前用户成功")


@router.put("/change-password")
async def update_password(payload: UpdatePasswordRequest, service: UserServiceDep,
                          user: CurrentUserDep) -> JSONResponse:
    await service.update_password(payload, user)
    return success_response(message="修改密码成功", data=True)


@router.post("/logout")
async def logout(service: UserServiceDep, user: CurrentUserDep) -> JSONResponse:
    await service.logout(user.id)
    return success_response(message="登出成功", data=True)


@router.post('/reset-password')
async def reset_password(user: CurrentUserDep, service: UserServiceDep) -> JSONResponse:
    await service.reset_password(user)
    return success_response(message="重置密码成功", data=True)
