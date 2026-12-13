"""全局 LLM Profile 接口。"""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.deps import LLMProfilesServiceDep
from app.models.llm_profiles import LLMProfile
from app.schemas.llm_profile import (
    LLMProfileCreate,
    LLMProfileOut,
    LLMProfileUpdate,
)
from app.utils.auth import CurrentUserDep, get_current_user
from app.utils.response import success_response

router = APIRouter(dependencies=[Depends(get_current_user)])


def _profile_out(profile: LLMProfile) -> LLMProfileOut:
    """统一转换为安全响应，禁止泄露 ciphertext。"""
    return LLMProfileOut.model_validate(profile)


@router.get("")
async def list_llm_profiles(
    service: LLMProfilesServiceDep,
    current_user: CurrentUserDep,
):
    profiles = await service.list_llm_profiles(current_user.id)
    return success_response(
        data=[_profile_out(profile) for profile in profiles],
        message="获取 llm 配置列表成功",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_llm_profile(
    payload: LLMProfileCreate,
    service: LLMProfilesServiceDep,
    current_user: CurrentUserDep,
):
    profile = await service.create_llm_profile(payload, current_user.id)
    return success_response(
        data=_profile_out(profile),
        message="创建 llm 配置成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.patch("/{profile_id}")
async def update_llm_profile(
    profile_id: UUID,
    payload: LLMProfileUpdate,
    service: LLMProfilesServiceDep,
    current_user: CurrentUserDep,
):
    profile = await service.update_llm_profile(
        profile_id,
        payload,
        current_user.id,
    )
    return success_response(
        data=_profile_out(profile),
        message="修改 llm 配置成功",
    )


@router.delete("/{profile_id}")
async def delete_llm_profile(
    profile_id: UUID,
    service: LLMProfilesServiceDep,
    current_user: CurrentUserDep,
):
    deleted = await service.delete_llm_profile(profile_id, current_user.id)
    return success_response(data=deleted, message="删除 llm 配置成功")


@router.post("/{profile_id}/set-default")
async def set_default_llm_profile(
    profile_id: UUID,
    service: LLMProfilesServiceDep,
    current_user: CurrentUserDep,
):
    profile = await service.set_default_llm_profile(
        profile_id,
        current_user.id,
    )
    return success_response(
        data=_profile_out(profile),
        message="设置默认 llm 配置成功",
    )


@router.get("/get-default")
async def get_default_llm_profile(
    service: LLMProfilesServiceDep,
    current_user: CurrentUserDep,
):
    profile = await service.get_default_llm_profile(current_user.id)
    return success_response(
        data=_profile_out(profile) if profile is not None else None,
        message="获取 llm 配置成功",
    )
