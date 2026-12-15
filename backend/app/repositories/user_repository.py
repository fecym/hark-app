from typing import cast
from uuid import UUID

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserToken
from app.schemas.user import UpdateUserRequest
from app.utils.time import utc_now


async def get_user_by_token(db: AsyncSession, token: str) -> User | None:
    """一次性查出 token 对应的有效用户。

    这里使用 JOIN，避免先查 user_tokens 再查 users 的两次数据库往返。
    同时保留数据库 token 校验，因此可以支持退出登录/删除 token 后立即失效。
    """
    stmt = (
        select(User)
        .join(UserToken, UserToken.user_id == User.id)
        .where(
            UserToken.token == token,
            UserToken.expires_at > utc_now(),
            User.is_active.is_(True),
        )
    )
    result = await db.execute(stmt.limit(1))
    return result.scalar_one_or_none()


class UserRepository:
    """用户数据访问层。

    这一层只关心“怎么读写数据库”，不判断业务规则。
    例如“邮箱不能重复”属于业务规则，放在 UserService。
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_token_by_user_id(self, user_id: UUID) -> str | None:
        result = await self.db.execute(select(UserToken).where(UserToken.user_id == user_id))
        return result.scalar_one_or_none()

    async def update_token_by_user_id(self, user_id: UUID, token: str, meta: dict):
        stmt = update(UserToken).where(UserToken.user_id == user_id).values(token=token, expires_at=meta["expires_at"],
                                                                            jti=meta["jti"])
        res = await self.db.execute(stmt)
        await self.db.commit()
        return res.rowcount > 0

    async def delete_token_by_user_id(self, user_id: UUID) -> bool:
        stmt = delete(UserToken).where(UserToken.user_id == user_id)
        res = await self.db.execute(stmt)
        await self.db.commit()
        return res.rowcount > 0

    async def get_by_id(self, user_id: UUID) -> User | None:
        # return await self.db.get(User, user_id)
        return cast(User | None, await self.db.get(User, user_id))

    async def get_user_by_token(self, token: str) -> User | None:
        return await get_user_by_token(self.db, token)

    async def get_by_username(self, username: str) -> User | None:
        result = await self.db.execute(select(User).where(or_(User.email == username, User.phone == username)))
        return result.scalar_one_or_none()

    async def list(self, *, limit: int, offset: int) -> list[User]:
        result = await self.db.execute(
            select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def create(self, *, email: str, display_name: str, password_hash: str) -> User:
        user = User(email=email, display_name=display_name, password=password_hash)
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update_by_id(self, user_id: UUID, data: UpdateUserRequest) -> User | None:
        result = await self.db.execute(update(User).where(User.id == user_id).values(
            **data.model_dump(
                # 没有值的不更新
                exclude_unset=True,  # 排除未设置的字段
                exclude_none=True  # 排除 None 值
            )
        ))
        await self.db.commit()
        return result.rowcount > 0
