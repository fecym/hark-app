from fastapi import APIRouter, HTTPException, status

router = APIRouter()


@router.post("")
async def start_game() -> None:
    """TODO：创建游戏 session，由服务端出题和计分。"""
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED)


@router.post("/{game_id}/answers")
async def submit_answer(game_id: str) -> None:
    """TODO：校验答案并更新游戏状态。"""
    _ = game_id
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED)
