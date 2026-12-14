from fastapi import APIRouter

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppError

router = APIRouter()


@router.post("")
async def start_game() -> None:
    """TODO：创建游戏 session，由服务端出题和计分。"""
    raise AppError(
        code=ErrorCode.NOT_IMPLEMENTED,
        message="游戏接口暂未实现",
        status_code=501,
    )


@router.post("/{game_id}/answers")
async def submit_answer(game_id: str) -> None:
    """TODO：校验答案并更新游戏状态。"""
    _ = game_id
    raise AppError(
        code=ErrorCode.NOT_IMPLEMENTED,
        message="游戏接口暂未实现",
        status_code=501,
    )
