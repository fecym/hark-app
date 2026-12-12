from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health_check() -> dict[str, str]:
    """最轻量的存活检查，后续可以增加数据库和模型供应商检查。"""
    return {"status": "ok"}
