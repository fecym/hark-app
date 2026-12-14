import logging
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.error_codes import ErrorCode
from app.core.exceptions import (
    AppError,
    BusinessRuleError,
    ConflictError,
    ResourceNotFoundError,
    UnauthorizedError,
)
from app.models.user import User, UserToken
from app.repositories.user_repository import UserRepository
from app.schemas.user import UpdatePasswordRequest, UpdateUserRequest, UserCreate

logger = logging.getLogger("app.users")


class UserService:
    """用户业务逻辑。

    路由层只负责 HTTP，Repository 只负责数据库；
    “检查重复邮箱、提交事务、处理并发冲突”放在这里。
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = UserRepository(db)

    async def create_user(self, payload: UserCreate):
        email = str(payload.email).strip().lower()

        if await self.repository.get_by_username(email):
            raise ConflictError("这个邮箱已经被使用了")

        try:
            user = await self.repository.create(
                email=email,
                display_name=payload.display_name,
                password_hash=security.hash_password(payload.password),
            )
            await self.db.commit()
            await self.db.refresh(user)
            return user
        except IntegrityError as exc:
            await self.db.rollback()
            # 只有唯一约束冲突才转换成“邮箱已存在”。
            # 其它 NOT NULL、外键等完整性错误必须继续抛出，不能伪装成重复邮箱。
            message = str(exc.orig).lower()
            if "unique" in message or "users.email" in message:
                raise ConflictError("这个邮箱已经被使用了") from exc
            raise

    async def get_token_by_user_id(self, user_id: UUID):
        return await self.repository.get_token_by_user_id(user_id)

    async def create_token(self, user_id: UUID):
        existing_token = await self.get_token_by_user_id(user_id)
            # await self.repository.delete_token_by_user_id(user_id)
        token, meta = security.create_access_token(user_id)
        if existing_token:
            updated =  await self.repository.update_token_by_user_id(user_id, token, meta)
            if updated:
                return await self.get_token_by_user_id(user_id)
            raise AppError(
                code=ErrorCode.INTERNAL_ERROR,
                message="登录状态创建失败，请稍后重试",
                status_code=500,
            )

        user_token = UserToken(
            user_id=user_id,
            token=token,
            expires_at=meta["expires_at"],
            jti=meta["jti"],
        )
        self.db.add(user_token)
        await self.db.commit()
        await self.db.refresh(user_token)
        return user_token

    async def login(self, username: str, password: str):
        user = await self.repository.get_by_username(username)
        if not user or not security.verify_password(password, user.password):
            # 不区分账号不存在和密码错误，统一返回 401。
            raise UnauthorizedError("用户名或密码不正确")
        token = await self.create_token(user.id)
        return token, user

    async def get_user(self, user_id: UUID) -> User:
        user = await self.repository.get_by_id(user_id)
        if user is None:
            raise ResourceNotFoundError("用户不存在", data={"userId": str(user_id)})
        return user

    async def list_users(self, *, limit: int, offset: int) -> list[User]:
        return await self.repository.list(limit=limit, offset=offset)

    async def update_user_by_id(self, user_id: UUID, payload: UpdateUserRequest):
        return await self.repository.update_by_id(user_id, payload)

    async def update_password(self, payload: UpdatePasswordRequest, user: User):
        # 不打印密码哈希或明文密码。只记录非敏感的业务日志。
        logger.info("changing password user_id=%s", user.id)
        if not security.verify_password(payload.old_password, user.password):
            raise BusinessRuleError(
                "旧密码错误",
                code=ErrorCode.INVALID_OLD_PASSWORD,
                status_code=400,
            )

        if payload.new_password == payload.old_password:
            raise BusinessRuleError(
                "新密码不能与旧密码相同",
                code=ErrorCode.PASSWORD_UNCHANGED,
                status_code=400,
            )

        user.password = security.hash_password(payload.new_password)
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return True

    async def logout(self, user_id: UUID):
        return await self.repository.delete_token_by_user_id(user_id)

    async def reset_password(self, user: User):
        user.password = security.hash_password("123456")
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return True
