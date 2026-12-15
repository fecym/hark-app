"""LLM Profile 业务逻辑。"""

from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import (
    decrypt_api_key,
    encrypt_api_key,
    get_api_key_last4,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.models.llm_profiles import LLMProfile
from app.schemas.llm_profile import LLMProfileCreate, LLMProfileUpdate


class LLMProfilesService:
    """负责模型配置的归属校验、API Key 加密和默认配置切换。"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_llm_profiles(self, user_id: UUID) -> list[LLMProfile]:
        query = (
            select(LLMProfile)
            .where(
                LLMProfile.user_id == user_id,
                LLMProfile.created_by_id == user_id,
            )
            .order_by(LLMProfile.created_at.desc())
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def create_llm_profile(
        self,
        payload: LLMProfileCreate,
        user_id: UUID,
    ) -> LLMProfile:
        exists = await self.db.execute(
            select(LLMProfile).where(
                LLMProfile.name == payload.name,
                LLMProfile.user_id == user_id,
                LLMProfile.created_by_id == user_id,
            )
        )
        if exists.scalar_one_or_none() is not None:
            raise ConflictError("模型配置名称已存在")

        ciphertext, last4 = self._encrypt_optional_api_key(payload.api_key)
        profile = LLMProfile(
            name=payload.name,
            provider=payload.provider,
            api_protocol=payload.api_protocol.value,
            base_url=payload.base_url,
            model_name=payload.model_name,
            timeout_seconds=payload.timeout_seconds,
            temperature=payload.temperature,
            max_output_tokens=payload.max_output_tokens,
            is_default=False,
            is_active=payload.is_active,
            user_id=user_id,
            created_by_id=user_id,
            api_key_ciphertext=ciphertext,
            api_key_last4=last4,
        )
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(profile)
        return profile

    async def update_llm_profile(
        self,
        profile_id: UUID,
        payload: LLMProfileUpdate,
        user_id: UUID,
    ) -> LLMProfile:
        profile = await self._get_owned_profile(profile_id, user_id)

        values = payload.model_dump(
            exclude_unset=True,
            exclude={"api_key"},
            mode="json",
        )
        if "api_key" in payload.model_fields_set:
            ciphertext, last4 = self._encrypt_optional_api_key(payload.api_key)
            values["api_key_ciphertext"] = ciphertext
            values["api_key_last4"] = last4

        if values:
            await self.db.execute(
                update(LLMProfile)
                .where(LLMProfile.id == profile.id)
                .values(**values)
            )
            await self.db.commit()
            await self.db.refresh(profile)

        return profile

    async def delete_llm_profile(self, profile_id: UUID, user_id: UUID) -> bool:
        profile = await self._get_owned_profile(profile_id, user_id)
        await self.db.execute(
            delete(LLMProfile).where(LLMProfile.id == profile.id)
        )
        await self.db.commit()
        return True

    async def set_default_llm_profile(
        self,
        profile_id: UUID,
        user_id: UUID,
    ) -> LLMProfile:
        profile = await self._get_owned_profile(profile_id, user_id)

        # 唯一默认索引要求先取消旧默认，再设置新默认，避免并发提交时撞唯一约束。
        await self.db.execute(
            update(LLMProfile)
            .where(
                LLMProfile.user_id == user_id,
                LLMProfile.created_by_id == user_id,
            )
            .values(is_default=False)
        )
        await self.db.execute(
            update(LLMProfile)
            .where(LLMProfile.id == profile.id)
            .values(is_default=True)
        )
        await self.db.commit()
        await self.db.refresh(profile)
        return profile

    async def get_default_llm_profile(self, user_id: UUID) -> LLMProfile | None:
        query = select(LLMProfile).where(
            LLMProfile.is_default.is_(True),
            LLMProfile.is_active.is_(True),
            LLMProfile.user_id == user_id,
            LLMProfile.created_by_id == user_id,
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    def decrypt_profile_api_key(profile: LLMProfile) -> str | None:
        """仅用于模型调用，禁止写入响应、日志或快照。"""
        if profile.api_key_ciphertext is None:
            return None
        return decrypt_api_key(profile.api_key_ciphertext)

    async def get_decrypted_api_key(
        self,
        profile_id: UUID,
        user_id: UUID,
    ) -> str | None:
        """仅供测试连接和模型调用使用，不能在查询接口返回。"""
        profile = await self._get_owned_profile(profile_id, user_id)
        return self.decrypt_profile_api_key(profile)

    async def _get_owned_profile(
        self,
        profile_id: UUID,
        user_id: UUID,
    ) -> LLMProfile:
        query = select(LLMProfile).where(
            LLMProfile.id == profile_id,
            LLMProfile.user_id == user_id,
            LLMProfile.created_by_id == user_id,
        )
        result = await self.db.execute(query)
        profile = result.scalar_one_or_none()
        if profile is None:
            raise ResourceNotFoundError("模型配置不存在")
        return profile

    @staticmethod
    def _encrypt_optional_api_key(api_key) -> tuple[str | None, str | None]:
        """统一处理可选 API Key，避免明文进入 ORM 或响应。"""
        if api_key is None:
            return None, None

        plaintext = api_key.get_secret_value().strip()
        if not plaintext:
            return None, None

        return encrypt_api_key(plaintext), get_api_key_last4(plaintext)
