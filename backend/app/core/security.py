import uuid
from datetime import timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.utils.time import utc_now

ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()


def create_access_token(user_id: UUID) -> tuple[str, dict]:
    now = utc_now()
    jti = str(uuid.uuid4())
    expires_at = now + timedelta(days=settings.access_token_expire_days)

    payload = {
        "sub": str(user_id),
        "jti": jti,
        "iat": now,
        "exp": expires_at,
    }

    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)
    return token, {"jti": jti, "expires_at": expires_at}


def hash_password(password: str) -> str:
    """只保存密码哈希，绝不能保存明文密码。"""
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)
