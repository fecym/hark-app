from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

DisplayName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
]
Password = Annotated[str, Field(min_length=6, max_length=128)]


class UserCreate(BaseModel):
    email: EmailStr
    display_name: DisplayName = Field(..., alias='displayName')
    password: Password

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class UserOut(BaseModel):
    id: UUID
    email: EmailStr
    phone: str | None = Field(default=None, max_length=13)
    display_name: str = Field(..., alias='displayName')
    is_active: bool = Field(..., alias='isActive')
    created_at: datetime = Field(..., alias='createdAt')

    model_config = ConfigDict(
        from_attributes=True,  # 允许从 orm 对象属性中行取值
        populate_by_name=True,  # alias / 字段名兼容
    )


class AuthSessionOut(BaseModel):
    access_token: str = Field(..., alias='accessToken')
    token_type: str = Field(default="bearer", alias='tokenType')
    expires_at: datetime = Field(..., alias='expiresAt')
    user: UserOut

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class AuthLogin(BaseModel):
    username: str = Field(min_length=1, max_length=320)  # 邮箱或手机号
    password: Password


class UpdateUserRequest(BaseModel):
    display_name: DisplayName | None = Field(default=None, alias='displayName')
    phone: str | None = Field(default=None, max_length=13)
    is_active: bool | None = Field(default=None, alias='isActive')

class UpdatePasswordRequest(BaseModel):
    old_password: str = Field(..., alias="oldPassword", description='新密码')
    new_password: str = Field(..., alias="newPassword", description='旧密码')