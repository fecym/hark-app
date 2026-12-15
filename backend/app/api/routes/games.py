"""小游戏 HTTP 路由。

这里刻意分成两个 router，是因为接口地址有两个不同的前缀：

- /api/conversations/{conversationId}/active-game
- /api/conversations/{conversationId}/games
- /api/game-sessions/{gameSessionId}/answers
- /api/game-sessions/{gameSessionId}/hint
- /api/game-sessions/{gameSessionId}/end

路由层只做三件事：收参数、调用 GameService、包装统一响应；
计分、判题、事务和状态流转全部放在 GameService 里。
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from starlette.responses import JSONResponse

from app.api.deps import GameServiceDep
from app.schemas.game import GameAnswerInput, GameStartInput
from app.utils.auth import CurrentUserDep, get_current_user
from app.utils.response import success_response

# 两个 router 都统一要求 Bearer Token，避免漏写鉴权。
conversation_router = APIRouter(dependencies=[Depends(get_current_user)])
session_router = APIRouter(dependencies=[Depends(get_current_user)])


# GET /api/conversations/{conversationId}/active-game
@conversation_router.get("/{conversation_id}/active-game")
async def get_active_game(
    conversation_id: UUID,
    service: GameServiceDep,
    current_user: CurrentUserDep,
) -> JSONResponse:
    """恢复当前会话正在进行的游戏；没有游戏时返回 data=null。"""
    result = await service.get_active_game(current_user.id, conversation_id)
    return success_response(
        data=(result.model_dump(by_alias=True, mode="json") if result is not None else None),
        message="当前游戏查询成功",
    )


# POST /api/conversations/{conversationId}/games
@conversation_router.post("/{conversation_id}/games")
async def start_game(
    conversation_id: UUID,
    payload: GameStartInput,
    service: GameServiceDep,
    current_user: CurrentUserDep,
) -> JSONResponse:
    """选择游戏类型并开始一局游戏。

    一局固定 5 题，第一版不调用大模型，也不读取 AIConfig / LLM Profile。
    重复调用同一类型的 start 接口是幂等的，不会重复创建游戏局。
    """
    result = await service.start_game(
        current_user.id,
        conversation_id,
        payload,
    )
    return success_response(
        data=result.model_dump(by_alias=True, mode="json"),
        message="游戏开始成功",
    )


# POST /api/game-sessions/{gameSessionId}/answers
@session_router.post("/{game_session_id}/answers")
async def submit_game_answer(
    game_session_id: UUID,
    payload: GameAnswerInput,
    service: GameServiceDep,
    current_user: CurrentUserDep,
) -> JSONResponse:
    """提交当前题目的答案。

    后端负责判题、加分、把 current_round_no 推进到下一题；
    最后一题完成后返回 nextRound=null 和 gameSummary 消息。
    """
    result = await service.submit_answer(
        current_user.id,
        game_session_id,
        payload,
    )
    return success_response(
        data=result.model_dump(by_alias=True, mode="json"),
        message="答案提交成功",
    )


# POST /api/game-sessions/{gameSessionId}/hint
@session_router.post("/{game_session_id}/hint")
async def request_game_hint(
    game_session_id: UUID,
    service: GameServiceDep,
    current_user: CurrentUserDep,
) -> JSONResponse:
    """查看当前题目的提示；重复请求同一题不会重复创建提示消息。"""
    result = await service.request_hint(
        current_user.id,
        game_session_id,
    )
    return success_response(
        data=result.model_dump(by_alias=True, mode="json"),
        message="提示获取成功",
    )


# POST /api/game-sessions/{gameSessionId}/end
@session_router.post("/{game_session_id}/end")
async def end_game(
    game_session_id: UUID,
    service: GameServiceDep,
    current_user: CurrentUserDep,
) -> JSONResponse:
    """主动退出当前游戏并生成战绩消息。"""
    result = await service.end_game(
        current_user.id,
        game_session_id,
    )
    return success_response(
        data=result.model_dump(by_alias=True, mode="json"),
        message="游戏已结束",
    )
