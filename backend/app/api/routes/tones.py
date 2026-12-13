"""语气模板接口。"""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.deps import ToneServiceDep
from app.models.tone import ToneTemplate
from app.schemas.tone import ToneOut, ToneWriteInput
from app.utils.auth import CurrentUserDep, get_current_user
from app.utils.response import success_response

router = APIRouter(dependencies=[Depends(get_current_user)])


def _tone_out(tone: ToneTemplate) -> ToneOut:
    return ToneOut.model_validate(tone)


@router.get("")
async def list_tones(
    service: ToneServiceDep,
    current_user: CurrentUserDep,
):
    tones = await service.list_tones(current_user.id)
    return success_response(
        data=[_tone_out(tone) for tone in tones],
        message="获取语气模板成功",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_tone(
    payload: ToneWriteInput,
    service: ToneServiceDep,
    current_user: CurrentUserDep,
):
    tone = await service.create_tone(payload, current_user.id)
    return success_response(
        data=_tone_out(tone),
        message="创建语气模板成功",
        status_code=status.HTTP_201_CREATED,
    )


@router.patch("/{tone_id}")
async def update_tone(
    tone_id: UUID,
    payload: ToneWriteInput,
    service: ToneServiceDep,
    current_user: CurrentUserDep,
):
    tone = await service.update_tone(tone_id, payload, current_user.id)
    return success_response(
        data=_tone_out(tone),
        message="修改语气模板成功",
    )


@router.delete("/{tone_id}")
async def delete_tone(
    tone_id: UUID,
    service: ToneServiceDep,
    current_user: CurrentUserDep,
):
    await service.delete_tone(tone_id, current_user.id)
    return success_response(message="删除语气模板成功")
