"""小游戏请求和响应模型。"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.game import GameRoundStatus, GameSessionStatus, GameType
from app.schemas.message import MessageOut


class GameBaseModel(BaseModel):
    """统一把 snake_case 转成前端需要的 camelCase。"""

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )


class GameStartInput(GameBaseModel):
    game_type: GameType = Field(..., alias="gameType")


class GameAnswerInput(GameBaseModel):
    client_message_id: str = Field(..., min_length=1, max_length=64)
    answer: str = Field(..., min_length=1, max_length=500)
    # 前端带上当前 roundId，后端可以识别“题目已经变化”的过期提交。
    round_id: UUID | None = Field(default=None, alias="roundId")


class GameRoundOut(GameBaseModel):
    id: UUID
    round_no: int
    prompt_text: str
    status: GameRoundStatus
    hint_text: str | None = None


class GameSessionOut(GameBaseModel):
    id: UUID
    conversation_id: UUID
    game_type: GameType
    status: GameSessionStatus
    score: int
    correct_count: int
    total_rounds: int
    streak: int
    max_streak: int
    current_round_no: int
    started_at: datetime
    ended_at: datetime | None = None


class GameActiveOut(GameBaseModel):
    game_session: GameSessionOut
    current_round: GameRoundOut | None = None


class GameStartOut(GameActiveOut):
    messages: list[MessageOut] = Field(default_factory=list)


class GameAnswerOut(GameBaseModel):
    is_correct: bool
    correct_answer: str | None = None
    game_session: GameSessionOut
    next_round: GameRoundOut | None = None
    messages: list[MessageOut] = Field(default_factory=list)


class GameHintOut(GameBaseModel):
    hint_text: str
    game_session: GameSessionOut
    current_round: GameRoundOut | None = None
    messages: list[MessageOut] = Field(default_factory=list)


class GameEndOut(GameBaseModel):
    game_session: GameSessionOut
    current_round: GameRoundOut | None = None
    messages: list[MessageOut] = Field(default_factory=list)
