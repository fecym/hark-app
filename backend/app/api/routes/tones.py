from fastapi import APIRouter, HTTPException, status

from app.data.tones import TONES
from app.schemas.tone import ToneCreate, ToneOut

router = APIRouter()


@router.get("", response_model=list[ToneOut])
async def list_tones() -> list[ToneOut]:
    """返回内置语气模板。自定义模板需要数据库和用户认证。"""
    return [ToneOut(**tone, builtin=True) for tone in TONES]


@router.post("", response_model=ToneOut, status_code=status.HTTP_201_CREATED)
async def create_tone(payload: ToneCreate) -> ToneOut:
    """TODO：写入当前用户的自定义模板。"""
    _ = payload
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="练习任务：创建 tone_templates 模型和 repository。",
    )
